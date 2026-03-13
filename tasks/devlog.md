# 课题组工具集平台 — 开发日志

## 规范

- 每完成一个阶段动作后回填此日志
- 格式：`### [日期] [阶段] [动作摘要]`
- 记录：完成了什么、关键决策、遗留问题

---

## 规划阶段

### 2026-03-11 需求调研与 PRD 制定

**完成内容：**
- 通过 NotebookLM 查询课题组信息安全研究笔记，获取三个工具的基本信息
- 读取三篇论文上下文文档（`ai上下文文件/` 目录下）
- 通过子代理并行分析三个工具的技术架构和数据结构
- 读取 `C:\Users\EDY\PRD.md` 用户初稿，综合所有信息生成最终版 PRD
- 读取 `C:\Users\EDY\extracted_context\prompt以及R示例.txt`，获取谣言检测六维 Prompt 模板和财务 MD&A 分析 Prompt

**关键决策：**
- Mock/Real 边界：深度学习推断全部 Mock，LLM 调用（谣言六维理由 + 财务原理性说明 + CoT 判别）全部 Real
- 数据库策略：三模块完全独立，演示阶段无强制登录，集成时加 JWT 中间层
- 表 5-6 扩展：确认在论文原始4字段基础上扩展 `confidence`（Double）和 `rationale`（String）
- 开发流程：使用 worktree 并行开发三模块，最后整合

**PRD 输出：**
- 计划文件：`C:\Users\EDY\.claude\plans\keen-churning-kay.md`
- 正式文档：`docs/PRD.md`（本次写入）

**遗留问题：**
- [ ] 财务模块 LLM-CoT 判别的具体 Prompt 结构待确认
- [ ] 虚假新闻模块 `details` 字段原文为图片，当前基于描述补齐，需最终确认
- [ ] 财务 MD&A Prompt 完整模板待整理（当前有三维度框架，缺逐字版本）

---

### 2026-03-11 项目目录初始化

**完成内容：**
- 创建项目目录结构：
  ```
  D:\个人项目\课题组工具集平台\
  ├── docs/           # PRD 等文档
  ├── tasks/          # 任务跟踪（todo.md, devlog.md, lessons.md）
  ├── tools/
  │   ├── rumor/      # 模块 A：谣言检测
  │   ├── fakenews/   # 模块 B：虚假新闻检测
  │   └── fraud/      # 模块 C：财务舞弊识别
  └── platform/       # 共享平台层（认证、网关）
  ```
- 写入 `docs/PRD.md`（完整 PRD 文档）
- 创建 `tasks/devlog.md`（本文件）
- 创建 `tasks/todo.md`（任务清单）

---

## 后续日志（持续回填）

<!-- 每完成一个开发动作后在此追加记录 -->

---

### 2026-03-12 模块 A 谣言检测前端 API 对接

**完成内容：**
- 重写 `tools/rumor/index.html` script 块，接入后端 13 个 API 接口
- 新增 toast 通知系统 + 人工复核 modal（`</body>` 前追加）
- 5 个视图全部接入真实 API：
  - 数据接入：文件上传 → `POST /data/upload`，成功后显示队列条目 + "开始检测"按钮
  - 传播图预测：`POST /posts/{id}/predict-graph` + `GET /predictions/{id}/graph`，D3 渲染，竞态防护
  - AI 多维分析：`GET /results` 展示已有结果；"↺ 重新生成"→ `POST /posts/{id}/llm-rationales`，骨架屏等待
  - 检测仪表盘：`POST /posts/{id}/classify`，真实 risk_score 驱动仪表盘动画
  - 结果归档：`GET /results`（分页/搜索/筛选）；PDF 下载；人工复核（标签原地更新）

**关键决策：**
- 保持单文件结构（无构建工具），便于演示
- `api()` 统一封装：解包 `json.data`，`code !== 0` 抛异常，`AbortController` 超时
- `renderRationales()` 取 `items[0].llm_rationales`（GET /results 路径）
- `submitReview()` 取响应 `final_label` 更新 DOM（非表单值）
- `viewDetail()` 直接调用 `initAnalysis(true)` 避免按钮闪现
- 后端同步修复：`classify()` 和 `llm_rationales()` 写入 `content_preview` 字段

**验收标准：** 见 `docs/superpowers/specs/2026-03-12-rumor-frontend-api-design.md` 第 8 节

---

### 2026-03-11 模块 A 谣言检测后端实现

**完成内容：**
- 实现完整 Flask 后端，目录 `tools/rumor/backend/`
- 目录结构：`app.py`（入口）、`config.py`、`db.py`、`utils.py`、`blueprints/`（4个蓝图）、`services/`（3个服务）、`tests/`

**已实现接口（13个）：**
- `POST /data/upload` — JSON/CSV 数据上传，存入 posts 集合
- `POST /data/api-config` — 流数据采集配置（关键词+频率）
- `GET /data/preprocessing-status` — 预处理进度统计
- `POST /posts/{id}/predict-graph` — 传播图预测（Mock，确定性 hash）
- `GET /predictions/{id}/graph` — 获取 D3.js 格式传播图
- `POST /posts/{id}/llm-rationales` — GLM-4.5 六维理由生成（Real，两阶段串行）
- `GET /analysis/{id}/semantic-vector` — 768维语义向量（Mock）
- `POST /posts/{id}/classify` — 谣言分类（Mock）
- `POST /posts/batch-classify` — 批量分类（Mock，单次最多100条）
- `GET /results` — 结果列表（筛选+搜索+分页）
- `GET /results/{id}` — 结果详情
- `POST /results/{id}/export-pdf` — PDF 报告导出（PyMuPDF）
- `POST /results/{id}/human-review` — 人工复核修正标签

**关键决策：**
- Mock 接口均用 `stable_hash(post_id)` 保证确定性（同一 post_id 返回相同结果）
- LLM 使用 `glm-4-flash`（免费版），六维 Prompt 串行调用，阶段二依赖阶段一结果
- 数据库操作均用 `update_one + upsert`，避免重复数据

**质量修复（代码审查后）：**
- `$regex` 查询用 `re.escape()` 防 ReDoS 攻击
- 分页参数增加 try/except 防非数字输入 500
- db.py 和 llm_rationales.py 使用双重检查锁保护懒加载线程安全
- batch_classify 改为 `$in` 一次批量查询，限制100条上限
- mock_graph.py 改用 enumerate 消除 O(n²)

**测试：**
- 6 个 smoke test 全部通过（不依赖真实 MongoDB 或 LLM key）

**启动方式：**
```bash
cd tools/rumor/backend
cp .env.example .env  # 填入 ZHIPUAI_API_KEY 和 MONGO_URI
pip install -r requirements.txt
python app.py  # 监听 http://0.0.0.0:5001
```

**遗留问题：**
- [ ] 前端 index.html 当前使用纯本地 Mock 数据，需接入后端 API（修改 JS 函数调用 fetch）

---

### 2026-03-13 模块B [节点2] Mock检测服务TDD完成
- 先写8个单元测试（test_mock_detect.py），确认ModuleNotFoundError失败
- 实现services/mock_detect.py：确定性hash，fake_prob+real_prob=1，text_only模式image字段为None
- 8个测试全部通过，已提交

### 2026-03-13 模块B [任务3] 检测接口TDD完成
- TDD：先写8个集成测试，确认404失败后实现detect.py
- POST /detect（单条）和POST /detect/batch（批量最多50条）
- modal_status自动判断（有image=multimodal，无=text_only）
- 8个测试全部通过

### 2026-03-13 模块B [任务4] 任务/结果/历史接口TDD完成
- TDD：先写10个集成测试，确认失败后实现tasks.py/results.py/history.py
- GET /tasks/{id}，GET /results/{id}（单条/批量自适应），GET /history（分页+筛选），DELETE /history/{id}（逻辑删除）
- 关键技术决策：create_app时将db注入app.extensions，解决测试mock作用域泄漏问题
- 10个测试全部通过，26个测试总计全部通过

### 2026-03-13 模块B [节点3] 统计接口TDD完成，全量测试通过
- TDD：先写4个统计接口测试，确认失败后实现blueprints/stats.py
- GET /stats：total/fake_count/real_count/modal_distribution/daily_trend(7天)
- 全量pytest通过（共30个测试），无真实MongoDB依赖

### 2026-03-13 模块B [节点4] 前端单文件HTML创建
- 创建 tools/fakenews/index.html（1789行，57KB）
- 5个视图全部实现：detect/batch/tasks/history/stats
- 设计体系与模块A完全一致：深色科技感主题，IBM Plex Mono + Playfair Display + Noto Serif SC字体
- ECharts 5集成：仪表盘（置信度）+ 雷达图（特征分）+ 饼图 + 柱状图 + 折线图共5个图表

### 2026-03-13 模块B [节点5] 前端功能确认
- detect视图：文本+图片URL输入，仪表盘/雷达图/进度条/折叠理由块/风险警告/详情卡片
- batch视图：多行文本或JSON文件上传，检测后表格展示，CSV导出
- tasks视图：task_id查询，状态卡片显示（pending/done/failed角标）
- history视图：label/日期筛选，分页表格，逻辑删除
- stats视图：4个KPI卡片，pie/bar/line三图表，进入时自动loadStats()
- API BASE：http://localhost:5002/api/v1/fakenews，api()函数统一封装
- toast通知：成功绿/错误红/信息蓝，3秒自动消失

### 2026-03-13 模块B [联调验证] Playwright前后端联调通过
- 启动后端 python app.py（端口5002）+ 前端 python -m http.server 8081
- DETECT视图：输入谣言性文本，API返回REAL/68.7%，仪表盘/雷达图/进度条/详情全部正确渲染
- BATCH视图：4条新闻批量检测，结果表格FAKE红/REAL绿标签，confidence/fake_prob数据正确
- HISTORY视图：检测记录从MongoDB读取并展示，result_id/label/confidence/时间戳准确
- STATS视图：total=5/real=5（累计数据），饼图/柱状图/7天折线图全部渲染
- 全量30个pytest通过，前后端API联调验证完毕

---

### 2026-03-13 模块C [节点1] 基础设施层创建
- 创建 tools/fraud/backend/ 目录结构
- app.py（Flask/CORS/4个蓝图/端口5003）、config.py、db.py(复制)、utils.py(复制)
- requirements.txt、.env.example、占位蓝图文件
- 验收：python -c "from app import create_app; create_app()" 输出OK

### 2026-03-13 模块C [节点2] Mock DAMF服务TDD完成
- 先写8个单元测试（test_mock_damf.py），确认ImportError失败
- 实现services/mock_damf.py：确定性hash，7组指标评分，risk_label/confidence/rationale
- 关键修复：created_at导致test_deterministic失败，移除该字段确保完全确定性
- 8个测试全部通过

### 2026-03-13 模块C [节点3] 财报管理接口TDD完成
- TDD：先写10个集成测试，确认404失败后实现blueprints/reports.py
- POST /reports/upload，POST /reports/{id}/upload-indicators，POST /reports/{id}/extract-chapters
- GET /reports（多维检索+分页），GET /reports/{id}（含indicators+chapters）
- 关键修复：Mock cursor不支持链式sort/skip/limit，加try/except兼容
- 10个测试全部通过

### 2026-03-13 模块C [节点4] LLM原理性说明+分类接口TDD完成
- 实现services/llm_fraud.py：generate_logic（OpenRouter）+ classify_cot（CoT JSON输出）
- 实现blueprints/logic.py：POST /reports/{id}/generate-logic（Real LLM+Mock fallback）
- 实现blueprints/classify.py：POST /classify/llm + POST /classify/damf + GET /results + GET /results/{id}
- 8个测试全部通过，全量18个测试通过

### 2026-03-13 模块C [节点5] 统计接口TDD完成，全量测试通过
- TDD：先写4个统计测试，实现blueprints/stats.py
- GET /stats/industry-distribution（MongoDB aggregate环形图数据）
- GET /stats/risk-overview（总数/高风险/正常/高风险率/7日趋势）
- 关键修复：utils.py中 make_ok(data or {}) 对空列表[]返回{}的bug → 改为 data if data is not None else {}
- 全量30个测试通过

### 2026-03-13 模块C [节点6] 前端单文件HTML创建
- 创建 tools/fraud/index.html（85KB，2452行）
- Bloomberg Terminal × 金融审计局风格：深海军蓝#0a0e1a + 财务金#d4a843 + Cormorant Garamond衬线字体
- 顶部滚动Ticker栏、背景细格纹、SVG圆环置信度、打字机效果渲染原理性说明
- 5个视图：REPORTS（行业分布图）/ PREPROCESS（7组指标分组输入）/ LOGIC（打字机渲染）/ CLASSIFY（双路径并排对比）/ STATS（4KPI+3图表）

### 2026-03-13 模块C [联调验证] 前后端联调通过
- 启动后端 python app.py（端口5003）+ 前端 python -m http.server 8082
- 上传财报（浦发银行600000）→ 章节提取 → DAMF判别（Normal/0.788）
- LLM原理性说明：真实调用 qwen/qwen-vl-plus，llm_used=true，生成专业审计分析文本
- LLM-CoT判别：真实LLM输出 risk_label/confidence/rationale
- REPORTS视图：行业分布环形图正常渲染，财报列表正确显示
- STATS视图：KPI卡片+3个ECharts图表全部渲染
- 前端Bug修复：列表字段名 items vs reports，已修复
- 关键决策：文本LLM模型使用 qwen/qwen-vl-plus（qwen2.5-72b-instruct:free 模型名无效）
