# 谣言检测前端对接设计文档

**日期**：2026-03-12
**范围**：`tools/rumor/index.html` 前端与 Flask 后端（端口 5001）的 API 对接
**方案**：全量重写 `<script>` 块，最小化 HTML 改动（方案一）

---

## 1. 目标

将谣言检测前端的 5 个视图从静态 Mock 数据切换为调用真实后端 API，实现完整的演示流程。

---

## 2. 全局架构

### 2.1 常量与状态

```javascript
const API_BASE = 'http://localhost:5001/api/v1/rumor';

const state = {
  currentPostId: null,   // 当前选中帖子 ID（上传后自动设为第一条）
  currentPredId: null,   // 最近一次传播图预测 ID
  resultsPage: 1,        // 结果归档当前页码
  resultsFilter: { label: '', query: '' },  // 结果归档筛选状态
  reviewTargetId: null   // 正在复核的 result_id
};
```

### 2.2 API 层

```javascript
// 统一 fetch 封装
// 后端统一响应格式：{ code, message, request_id, data }
// api() 返回 response.data（即 JSON 中 data 字段）
// code !== 0 时抛出 Error(message)
// 网络错误（fetch 失败）抛出异常
// LLM 接口超时：通过 AbortController + setTimeout(60000) 实现
async function api(method, path, body = null, isFile = false, timeoutMs = 15000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const opts = { method, signal: controller.signal };
    if (body && !isFile) {
      opts.headers = { 'Content-Type': 'application/json' };
      opts.body = JSON.stringify(body);
    } else if (body) {
      opts.body = body; // FormData
    }
    const res = await fetch(API_BASE + path, opts);
    const json = await res.json();
    if (json.code !== 0) throw new Error(json.message);
    return json.data;
  } finally {
    clearTimeout(timer);
  }
}
// LLM 调用示例：api('POST', path, body, false, 60000)
```

### 2.3 通知系统

```javascript
function toast(msg, type = 'info')  // type: 'info' | 'warn' | 'error' | 'ok'
// 右下角弹出，2 秒后自动消失
```

---

## 3. 用户操作主流程

```
数据接入
  └─ 选择/拖拽文件 → POST /data/upload
     → 成功：队列顶部插入新条目 + "开始检测"按钮
        state.currentPostId = post_ids[0]
     → 点击"开始检测" → 跳转传播图视图

传播图预测
  └─ 进入视图时自动调用（若 currentPostId 有效）：
     POST /posts/{id}/predict-graph  { checkpoint_minutes: 30 }
     → state.currentPredId = pred_id
     GET /predictions/{pred_id}/graph
     → D3 渲染真实 nodes/links
  └─ 切换时间截点 → 重新调用上述两个接口
  └─ "进入AI分析"按钮 → 跳转分析视图

AI 多维分析
  └─ 进入视图时展示已有分析结果（GET /results?post_id={id} 取最新）
  └─ "重新生成"按钮 → POST /posts/{id}/llm-rationales
     → 骨架屏等待（最长 60s）
     → 成功：动态渲染 6 个 accordion 条目

检测仪表盘
  └─ 进入视图时自动调用：POST /posts/{id}/classify
     → 用 risk_score/confidence 驱动仪表盘动画
     → 动态渲染 3 个 metric-card

结果归档
  └─ 进入视图时自动调用：GET /results（分页、筛选）
  └─ 搜索框/下拉筛选 change → 重新 fetch（page 重置为 1）
  └─ 分页按钮 → 更新 state.resultsPage → 重新 fetch
  └─ "详情"→ state.currentPostId = item.post_id → 跳分析视图（只读）
  └─ "复核"→ 弹出 #review-modal → POST /results/{id}/human-review
  └─ "PDF" → POST /results/{id}/export-pdf → Blob 下载
```

---

## 4. HTML 改动清单

### 新增动态锚点（现有 HTML 内）

| 元素 | 改动 |
|------|------|
| `.queue-list` | 保留静态示例；上传成功后在顶部 `prepend` 新条目 + "开始检测"按钮 |
| `.post-card`（graph视图） | 内容改为 JS 动态渲染 |
| `.op-content`/`.pub-grid`（analysis视图） | 动态渲染 |
| `.accordion-item` × 6 | 分析前隐藏，分析后动态生成 |
| `<tbody>`（results视图） | 清空后动态渲染 |
| `.results-footer` | 分页动态渲染 |

### 新增 HTML（`</body>` 前追加）

```html
<!-- Toast 通知 -->
<div id="toast" style="position:fixed;bottom:24px;right:24px;..."></div>

<!-- 人工复核 Modal -->
<div id="review-modal" style="display:none;position:fixed;inset:0;...">
  <!-- option value 必须等于中文显示文本，与后端枚举 ["真谣言","假谣言","未证实","非谣言"] 一致 -->
  <select id="review-label">
    <option value="真谣言">真谣言</option>
    <option value="假谣言">假谣言</option>
    <option value="未证实">未证实</option>
    <option value="非谣言">非谣言</option>
  </select>
  <button onclick="submitReview()">确认</button>
  <button onclick="closeReviewModal()">取消</button>
</div>
```

---

## 5. 各视图 API 对接详情

### 5.1 数据接入视图

```
handleFileSelect(files)
  → FormData append file
  → POST /data/upload（multipart/form-data）
  → 响应：{ inserted: N, post_ids: [...] }
  → state.currentPostId = post_ids[0]
  → 队列列表顶部 prepend 条目：文件名 · N条记录 · 就绪
  → "开始检测"按钮出现
```

### 5.2 传播图预测视图

```
initGraph()
  1. 检查 state.currentPostId，无则 toast+跳数据接入
  2. POST /posts/{id}/predict-graph { checkpoint_minutes }
     响应：{ pred_id, node_count, avg_confidence, max_depth, checkpoint_minutes }
     → state.currentPredId = pred_id
     → stat-nodes  = node_count
     → stat-conf   = avg_confidence
     → stat-depth  = max_depth
  3. GET /predictions/{pred_id}/graph
     响应：{ nodes, links, meta }
     → stat-predicted = nodes.filter(n => !n.is_observed).length  ← 前端自行过滤
     → 用 { nodes, links } 驱动 D3 forceSimulation（核心逻辑不变）

selectCheckpoint(btn, minutes)
  → 若当前正在加载（loading 标志为 true）则忽略点击（禁用按钮防竞态）
  → currentCheckpoint = minutes → initGraph()
```

### 5.3 AI 多维分析视图

```
initAnalysis(readonly = false)
  1. 检查 currentPostId，无则 toast+跳数据接入
  2. GET /results?post_id={id}&page_size=1
     响应：{ total, page, page_size, items: [...] }
     → 取 items[0]（若有）
     → 若 items[0].llm_rationales 存在 → renderRationales(items[0].llm_rationales, items[0].risk_score)
     → 若无 → 显示"暂无分析，点击生成"提示
  3. readonly 模式（从结果归档"详情"跳入）：
     → 隐藏"重新生成"按钮，不触发任何写操作

renderRationales(rationales, riskScore)
  → 动态生成 6 个 accordion-item
  → stage_1_fact_review: source_background/emotional_words/logic_fallacy
  → stage_2_user_review: publisher_motivation/emotion_incitation/credibility
  → riskScore 驱动 risk-indicator 位置（left = riskScore * 100 + '%'）

generateAnalysis()  ← "重新生成"按钮（只读模式下隐藏）
  → 显示骨架屏（6个灰色 placeholder，各 40px 高）
  → POST /posts/{id}/llm-rationales（timeoutMs = 60000）
  → 响应结构：api() 解包后的 data = { result_id, llm_rationales: { stage_1_fact_review, stage_2_user_review } }
    （注意：该接口不返回 risk_score，需沿用 existingRiskScore 或保持当前值）
  → 成功 → renderRationales(data.llm_rationales, existingRiskScore)
  → AbortError（超时）→ toast("分析超时，请重试", 'error')，恢复旧内容
  → 其他错误 → toast(error.message, 'error')，恢复旧内容
```

**流程断点说明：** 若用户跳过 AI 分析视图直接进入仪表盘，`analysis_results` 中只有 `classify` 写入的字段（`final_label/risk_score/confidence`），`llm_rationales` 为空。此时分析视图显示"暂无分析"，归档表格"详情"跳入分析视图同样显示"暂无分析"，行为一致，无需特殊处理。

### 5.4 检测仪表盘视图

```
initDashboard()
  1. 检查 currentPostId
  2. POST /posts/{id}/classify
     响应：{ final_label, risk_score, confidence }
  3. 动画驱动：target = risk_score（替换原硬编码 0.847）
  4. 更新 metric-card：
     - 综合风险评分 = risk_score
     - 检测置信度   = (confidence * 100).toFixed(1) + '%'
     - 预测传播规模 = 保留 Mock（演示场景固定展示，后端未提供该指标）
  5. gauge-label-final 文本 = final_label
```

### 5.5 结果归档视图

```
loadResults()
  → state.resultsFilter = { label: string, query: string }
     query 字段对应后端参数 post_id（后端用 $regex 模糊匹配）
     query/label 为空字符串时省略对应 URL 参数（不传 post_id= 或 label=）
  → GET /results?page={p}&page_size=20[&label={l}][&post_id={query}]
  → renderResultsTable(items)
  → renderPagination(total, page, page_size)

renderResultsTable(items)
  → 清空 <tbody>，动态生成行
  → "详情"：state.currentPostId = item.post_id → switchView('analysis')
  → "复核"：openReviewModal(item.result_id, item.final_label)（modal 预选当前标签）

submitReview()
  → POST /results/{id}/human-review { final_label: reviewLabel.value }
  → 响应 data = { result_id, final_label }（取响应中的 final_label 更新 DOM，防止前后端不一致）
  → 成功 → 该行 .label-badge 文本和 class 原地更新 → closeReviewModal()
  → 失败 → toast(error.message, 'error')，不关闭 modal
  → "PDF" ：exportPDF(item.result_id)

exportPDF(result_id)
  → fetch POST /results/{id}/export-pdf（不经过 api() 封装，直接 fetch）
  → 检查 response.ok && Content-Type.includes('application/pdf')
    → 是：response.blob() → URL.createObjectURL → <a download> 触发下载
    → 否：尝试 response.json() 取 json.message；若 parse 失败则降级为 "导出失败"
          → toast(errorMsg, 'error')

submitReview()
  → POST /results/{id}/human-review { final_label }
  → 成功 → 该行标签原地更新 → closeReviewModal()
```

---

## 6. 错误处理

| 场景 | 处理方式 |
|------|----------|
| 后端未启动 | `toast("后端连接失败，请确认服务已启动 (port 5001)", 'error')` |
| currentPostId 为空 | `toast("请先上传数据", 'warn')` + 自动跳回数据接入视图 |
| LLM 超时 (>60s) | 骨架屏消失，toast 提示，恢复旧分析结果 |
| PDF (PyMuPDF未装) | toast 显示后端错误原因 |
| 404（post/result不存在） | toast 显示具体错误，视图保持当前状态 |

---

## 7. 不改动的部分

- 所有 CSS 样式
- D3 forceSimulation 核心逻辑（仅数据源改为 API 返回值）
- 仪表盘动画函数（仅 target 值改为真实数据）
- 导航切换逻辑（`switchView`）的结构
- 图例、tooltip、zoom 控件

---

## 8. 验收标准

1. 上传 JSON/CSV 文件成功后队列列表更新，"开始检测"按钮出现
2. 传播图视图渲染真实后端返回的 nodes/links，切换时间截点重新渲染
3. AI分析视图可触发 LLM 生成，骨架屏正常显示，结果正确渲染
4. 检测仪表盘仪表盘读数来自真实 classify 接口
5. 结果归档表格展示真实数据，分页/筛选/搜索正常工作
6. PDF 导出文件可下载，人工复核标签原地更新
7. 后端不可达时 toast 提示，不崩溃
8. 切换时间截点到 60 分钟后，传播图节点数应多于 30 分钟时（Mock 确定性验证）
9. 从结果归档"详情"跳入分析视图时，"重新生成"按钮不可见
