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
async function api(method, path, body = null, isFile = false) {
  // 统一 fetch 封装
  // 返回 response.data，网络错误抛出异常
}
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
  <select id="review-label">真谣言/假谣言/未证实/非谣言</select>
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
     → state.currentPredId = pred_id
     → 更新 stat-nodes/stat-predicted/stat-conf/stat-depth
  3. GET /predictions/{pred_id}/graph
     → 用 { nodes, links } 驱动 D3 forceSimulation（逻辑不变）

selectCheckpoint(btn, minutes)
  → currentCheckpoint = minutes → initGraph()
```

### 5.3 AI 多维分析视图

```
initAnalysis()
  1. 检查 currentPostId，无则 toast+跳数据接入
  2. 尝试 GET /results?post_id={id}&page_size=1
     → 若有 llm_rationales → renderRationales(data)
     → 若无 → 显示"暂无分析，点击生成"提示

renderRationales(rationales)
  → 动态生成 6 个 accordion-item
  → stage_1_fact_review: source_background/emotional_words/logic_fallacy
  → stage_2_user_review: publisher_motivation/emotion_incitation/credibility
  → risk_score 驱动 risk-indicator 位置

generateAnalysis()  ← "重新生成"按钮
  → 显示骨架屏（6个灰色 placeholder）
  → POST /posts/{id}/llm-rationales
  → 成功 → renderRationales()
  → 失败 → toast error，恢复旧内容
```

### 5.4 检测仪表盘视图

```
initDashboard()
  1. 检查 currentPostId
  2. POST /posts/{id}/classify
     → { final_label, risk_score, confidence }
  3. 动画驱动：target = risk_score（替换原硬编码 0.847）
  4. 更新 metric-card：风险评分/置信度/（传播规模保留Mock）
```

### 5.5 结果归档视图

```
loadResults()
  → GET /results?page={p}&page_size=20&label={l}&post_id={q}
  → renderResultsTable(items)
  → renderPagination(total, page, page_size)

renderResultsTable(items)
  → 清空 <tbody>，动态生成行
  → "详情"：state.currentPostId = item.post_id → switchView('analysis')
  → "复核"：openReviewModal(item.result_id, item.final_label)
  → "PDF" ：exportPDF(item.result_id)

exportPDF(result_id)
  → fetch POST /results/{id}/export-pdf
  → response.blob() → URL.createObjectURL → <a> download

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
