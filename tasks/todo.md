# 课题组工具集平台 — 任务清单

## 说明

- `[x]` 已完成
- `[ ]` 待完成
- `[~]` 进行中

---

## 阶段 0：规划与文档（已完成）

- [x] 需求调研：NotebookLM 查询 + 论文上下文文档分析
- [x] 确定 Mock/Real 边界
- [x] 确定数据库策略（三模块独立 + 无强制登录）
- [x] 获取谣言检测六维 Prompt 模板（v1）
- [x] 获取财务 MD&A 分析 Prompt 框架
- [x] 制定完整 PRD（`docs/PRD.md`）
- [x] 初始化项目目录结构
- [x] 创建开发日志（`tasks/devlog.md`）
- [x] 创建任务清单（本文件）

---

## 阶段 1：后端骨架搭建

### 1.1 平台层（platform/）

- [ ] 初始化 FastAPI 项目骨架
- [ ] 配置统一返回结构 `{code, message, request_id, data}`
- [ ] 实现错误码体系（40001/40101/40301/40401/42901/50001/50011）
- [ ] 实现 JWT 认证中间件（可选，演示阶段可跳过）
- [ ] 编写 `/api/v1/auth/*` 认证接口（register/login/logout/profile）

### 1.2 模块 A：谣言检测后端（tools/rumor/）

- [ ] 初始化 Flask 项目骨架（或接入 FastAPI）
- [ ] 配置 MongoDB 连接（谣言数据集、传播预测、分析结果）
- [ ] 实现数据上传接口（JSON/CSV，`POST /api/v1/rumor/data/upload`）
- [ ] 实现传播图预测接口（Mock，`POST /api/v1/rumor/posts/{id}/predict-graph`）
- [ ] 实现 LLM 六维理由生成接口（Real，`POST /api/v1/rumor/posts/{id}/llm-rationales`）
  - [ ] Prompt 1：来源与背景分析（GLM-4.5）
  - [ ] Prompt 2：极端语言识别
  - [ ] Prompt 3：逻辑一致性检查
  - [ ] Prompt 4：动机意图刻画（依赖 R1-R3）
  - [ ] Prompt 5：情感倾向分析（依赖 R1-R3）
  - [ ] Prompt 6：可信度评估（依赖 R1-R3）
- [ ] 实现谣言分类接口（Mock，`POST /api/v1/rumor/posts/{id}/classify`）
- [ ] 实现结果列表与详情接口
- [ ] 实现人工复核接口（`POST /api/v1/rumor/results/{id}/human-review`）
- [ ] 实现 PDF 导出接口

### 1.3 模块 B：虚假新闻检测后端（tools/fakenews/）

- [ ] 初始化 Django 4 + DRF 项目骨架
- [ ] 配置 MongoDB 连接（新闻数据、任务、结果）
- [ ] 实现单条检测接口（Mock，`POST /api/v1/fakenews/detect`）
  - [ ] 文本编码模拟（BERT 768维）
  - [ ] 图像编码模拟（ViT 768维）
  - [ ] MCL-MFND 推断 Mock（含 feature_scores）
  - [ ] 返回 reasons + details 字段
- [ ] 实现批量检测接口（Mock，`POST /api/v1/fakenews/detect/batch`）
- [ ] 实现任务状态查询接口
- [ ] 实现历史记录接口（列表/删除）
- [ ] 实现统计分析接口（类型分布/来源占比/趋势）

### 1.4 模块 C：财务舞弊识别后端（tools/fraud/）

- [ ] 初始化 Flask 项目骨架
- [ ] 配置 MongoDB + GridFS 连接
- [ ] 实现 PDF 上传接口（GridFS 存储，`POST /api/v1/fraud/reports/upload`）
- [ ] 实现 XLSX 财务指标上传接口（7组35个子指标）
- [ ] 实现章节文本抽取接口（异步，`POST /api/v1/fraud/reports/{id}/extract-chapters`）
- [ ] 实现 LLM 原理性说明生成接口（Real，`POST /api/v1/fraud/reports/{id}/generate-logic`）
  - [ ] MD&A 三维分析（情感语调/文本可读性/陈述明确性）
  - [ ] 流式输出（打字机效果）
- [ ] 实现 LLM-CoT 判别接口（Real，`POST /api/v1/fraud/reports/{id}/classify/llm`）
- [ ] 实现 DAMF 判别接口（Mock，`POST /api/v1/fraud/reports/{id}/classify/damf`）
- [ ] 实现财报列表与详情接口（多维检索）
- [ ] 实现结果导出接口（Word/PDF）
- [ ] 实现统计接口（行业分布/风险概览）

---

## 阶段 2：前端对接（用户自行完成）

- [x] 谣言检测前端（原生 HTML+D3.js，接入后端 API，5个视图全部完成）
- [ ] 虚假新闻检测前端（React + Ant Design）
- [ ] 财务舞弊识别前端（HTML5 + ECharts）
- [ ] 平台统一入口首页

---

## 阶段 3：整合与联调

- [ ] 三模块 API 统一前缀验证（/api/v1/rumor|fakenews|fraud）
- [ ] 跨模块任务中心联调
- [ ] 演示路径走通（登录→上传→检测→查看→导出）
- [ ] 性能验证（Mock < 5s，LLM < 30s）

---

## 待确认事项

- [ ] 财务模块 LLM-CoT 判别的 Prompt 结构
- [ ] 虚假新闻 `details` 字段最终确认（原文为图片）
- [ ] 财务 MD&A Prompt 完整逐字模板

---

## 备注

- PRD 参考：`docs/PRD.md`
- 开发日志：`tasks/devlog.md`
- 论文上下文：`ai上下文文件/` 目录
- Prompt 模板原文：`C:\Users\EDY\extracted_context\prompt以及R示例.txt`
