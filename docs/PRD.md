# 课题组工具集平台 (Demo) — 产品需求文档

## 1. 背景与目标

将三套研究系统整合为一个统一入口的可演示工具平台，强调前端展示与交互闭环，提供可直接用于前后端分离开发的接口与数据结构规范。

- **模块 A**：社交媒体谣言早期检测与分析（PreERD/MR-PreERD + LLM 多视角理由）
- **模块 B**：多模态虚假新闻检测（MCL-MFND + 多任务学习）
- **模块 C**：上市公司财务舞弊识别（DAMF + LLM 启发式逻辑/CoT）

## 2. 非目标（范围控制）

- 不实现论文中的深度学习训练与推断细节（HeGAN/GNN/MCL-MFND/DAMF 等推断结果使用符合论文数据结构的 Mock 返回）。
- 不追求生产级运维与安全合规完备性（但接口规范、鉴权与错误码需可用）。

## 3. 核心原则

### 3.1 Mock 与 Real 的边界

| 类别 | 策略 | 说明 |
|------|------|------|
| 深度学习推断 | **Mock** | 后端不执行真实推断，按输入 id/哈希返回预置结果。返回体必须与论文数据结构一致 |
| 大语言模型调用 | **Real** | LLM "理由生成/原理性说明/启发式判别"必须真实调用 API。输出含 `model_name`、`prompt_version`、`generated_at` |

### 3.2 数据结构遵循

PRD 中的字段名、类型、嵌套结构以三份论文上下文文档为准：
- `C:\Users\EDY\extracted_context\第5章 社交媒体谣言早期检测与分析系统的实现.txt`
- `C:\Users\EDY\extracted_context\第五章 虚假新闻检测系统实现与应用.txt`
- `C:\Users\EDY\extracted_context\第5章 基于双层注意力机制架构的财务舞弊识别系统.txt`

---

## 4. 平台总体设计

### 4.1 统一入口与模块化工作台

平台提供统一首页与左侧导航，三个检测模块以独立"子工作台"呈现：

- 工作台 1：谣言早期检测
- 工作台 2：多模态虚假新闻检测
- 工作台 3：财务舞弊识别

### 4.2 统一 API 网关与路由

```
GET/POST /api/v1/auth/*       认证与用户
GET/POST /api/v1/rumor/*      谣言模块
GET/POST /api/v1/fakenews/*   虚假新闻模块
GET/POST /api/v1/fraud/*      财务舞弊模块
```

### 4.3 通用返回结构与错误码

```json
{
  "code": 0,
  "message": "ok",
  "request_id": "uuid",
  "data": {}
}
```

| 错误码 | 含义 |
|--------|------|
| `0` | 成功 |
| `40001` | 参数校验失败 |
| `40101` | 未登录或 Token 无效 |
| `40301` | 权限不足 |
| `40401` | 资源不存在 |
| `42901` | 频率限制 |
| `50001` | 服务端错误 |
| `50011` | LLM 调用失败（仅 Real 链路） |

### 4.4 认证与权限（RBAC）

- 登录返回 `access_token`（JWT），前端携带 `Authorization: Bearer <token>`
- 角色 `role` 影响：
  - **管理员**：配置数据接入、关键词、采集频率、系统参数
  - **分析员/审计员**：运行检测、查看结果、导出报告

---

## 5. 模块 A：社交媒体谣言早期检测与分析

### 5.1 技术摘要

| 项目 | 说明 |
|------|------|
| 前端 | Vue3 + Element Plus，D3.js（传播图），ECharts（图表） |
| 后端 | Flask，Celery 任务队列，Redis 缓存 |
| 数据库 | MongoDB（文档存储）+ MySQL（核心业务）+ Redis |
| 核心模型 | HeGAN（传播预测）+ GraphSAGE（节点嵌入）+ Hierarchical GAT（检测）+ BERT（文本编码）+ GLM-4.5（LLM 理由生成） |

### 5.2 数据字典

#### 表 5-1：用户表

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `user_id` | ObjectId | 用户唯一 ID (PK) |
| `username` | String | 用户名 |
| `password_hash` | String | 密码（SHA-256 加盐） |
| `email` | String | 邮箱 |
| `role` | String | 权限等级（RBAC） |
| `created_at` | Date | 创建时间 |

#### 表 5-2：谣言数据集表

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `post_id` | String | 帖子唯一 ID |
| `content` | String | 帖子文本 |
| `publisher_info` | Object | 内嵌文档（异构用户画像，含认证状态、粉丝数、信用分等） |
| `publish_time` | Date | 发布时间 |

#### 表 5-3：传播预测结果表

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `pred_id` | ObjectId | 预测记录唯一 ID |
| `post_id` | String | 关联帖子 ID |
| `check_point` | String | 检测时间截点（如"发布后30分钟"） |
| `predicted_graph` | Object | 预测传播树结构（见下方 JSON） |
| `node_count` | Int32 | 预测节点规模 |
| `avg_confidence` | Double | 平均链路置信度 |

`predicted_graph` 结构（D3.js 渲染用）：

```json
{
  "nodes": [
    { "id": "u1", "is_observed": true, "influence": 0.8, "verified": false, "followers": 1200 },
    { "id": "u2", "is_observed": false, "influence": 0.3, "verified": false, "followers": 50 }
  ],
  "links": [
    { "source": "u1", "target": "u2", "confidence": 0.62, "is_predicted": true }
  ]
}
```

渲染规则：
- 中心红点：源帖子
- 黑色实线（`is_predicted: false`）：已观测转发
- 灰色虚线（`is_predicted: true`）：HeGAN 预测路径
- 边粗细 → `confidence`；节点颜色深浅 → `influence`

#### 表 5-4：多视角分析结果表

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `result_id` | ObjectId | 分析结果唯一 ID |
| `post_id` | String | 关联帖子 ID |
| `llm_rationales` | Object | 六维分析理由文本（见下方 JSON） |
| `semantic_vec` | Array | 融合语义特征向量（BERT 编码） |
| `risk_score` | Double | 谣言概率值（0-1） |
| `final_label` | String | 判别标签：`真谣言` / `假谣言` / `未证实` / `非谣言` |

`llm_rationales` 结构（两阶段六维度，Real 调用 LLM 生成）：

```json
{
  "stage_1_fact_review": {
    "source_background": "该帖子来源于未认证的个人账号，发布者注册时间仅3天...",
    "emotional_words": "文本中包含'震惊''紧急扩散'等高度情绪化词汇...",
    "logic_fallacy": "帖子声称A导致B，但缺乏因果链条的中间证据..."
  },
  "stage_2_user_review": {
    "publisher_motivation": "发布者近期密集转发同类话题，疑似有组织传播...",
    "emotion_incitation": "使用感叹号频率异常，煽动性评分0.82...",
    "credibility": "发布者信用评分偏低，历史帖子中有3条已被辟谣..."
  },
  "model_name": "glm-4.5",
  "prompt_version": "v1",
  "generated_at": "2025-03-10T10:30:00Z"
}
```

### 5.3 LLM 多视角理由生成（Real）

**两阶段串行工作流**：
- Prompt 1-3（事实审查）：背景来源 → 情绪化词汇 → 逻辑谬误
- Prompt 4-6（行为审查）：发布者动机 → 情感煽动性 → 可信度

后续 Prompt 使用前阶段结论作为上下文，形成递进式深度分析。每维度独立产出可展示文本，持久化到 `llm_rationales`。

> Prompt 模板已获取，见附录 A。`prompt_version=v1`。

### 5.4 前端页面规格

| 页面 | 功能 | 关键展示元素 |
|------|------|------------|
| 登录注册 | 工号+密码+验证码登录，5次错误锁定15分钟 | 表单、安全提示 |
| 数据接入 | 拖拽上传 JSON/CSV，自动格式校验 | 上传区、字段校验结果、API 配置面板（关键词+采集频率） |
| 预处理队列 | 实时进度推送 | 进度条百分比、状态标签（处理中→就绪） |
| 传播预测 | D3.js 力导向图 | 红色源节点、实线/虚线边、节点大小=影响力 |
| AI 分析详情 | 左：原帖；右：6个可折叠面板 | 六维分析文本（LLM 生成） |
| 检测仪表盘 | 风险指针 | 三色仪表盘（绿/黄/红）、置信度%、右侧风险特征列表（传播爆发力、情感煽动指数、逻辑漏洞数） |
| 结果归档 | 表格+筛选+搜索 | 详情按钮、导出 PDF、人工复核（修正标签） |

### 5.5 API

```
POST   /api/v1/rumor/data/upload                        上传 JSON/CSV 数据集
POST   /api/v1/rumor/data/api-config                    配置流数据采集（关键词、频率）
GET    /api/v1/rumor/data/preprocessing-status           预处理进度查询

POST   /api/v1/rumor/posts/{post_id}/predict-graph       传播结构预测 (Mock)
GET    /api/v1/rumor/predictions/{pred_id}/graph          获取预测图 (D3.js 格式)

POST   /api/v1/rumor/posts/{post_id}/llm-rationales       LLM 六维理由生成 (Real)
GET    /api/v1/rumor/analysis/{result_id}/semantic-vector  获取语义向量

POST   /api/v1/rumor/posts/{post_id}/classify             谣言检测 (Mock)
POST   /api/v1/rumor/posts/batch-classify                 批量检测 (Mock)

GET    /api/v1/rumor/results                              结果列表（筛选+搜索）
GET    /api/v1/rumor/results/{result_id}                  结果详情

POST   /api/v1/rumor/results/{result_id}/export-pdf       导出 PDF 报告
POST   /api/v1/rumor/results/{result_id}/human-review     人工复核修正标签
```

---

## 6. 模块 B：多模态虚假新闻检测

### 6.1 技术摘要

| 项目 | 说明 |
|------|------|
| 前端 | React + Ant Design + Axios + React Router |
| 后端 | Django 4 + DRF (Django REST Framework) |
| 数据库 | MongoDB（主库）+ Redis（缓存+任务队列） |
| 核心模型 | BERT（文本编码，768维）+ ViT（图像编码，768维）+ MCL-MFND（模态解耦+CMD对齐+Logit Pool融合）+ TAR-ML（三层多任务优化） |

### 6.2 数据字典

#### 用户集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `user_id` | ObjectId | 用户唯一 ID |
| `username` | String | 用户名 |
| `password_hash` | String | 加密密码 |
| `email` | String | 邮箱 |
| `role` | String | 权限等级 |
| `token` | String | 当前有效 Token |
| `created_at` | ISODate | 创建时间 |

#### 新闻数据集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `news_id` | ObjectId | 新闻唯一 ID |
| `text` | String | 新闻文本内容 |
| `image` | Object | 图像信息 `{ file_id: ObjectId, mime: String, url: String }` |
| `source` | String | 媒体来源 |
| `news_type` | String | 新闻类型（政治/社会/娱乐等） |
| `modal_status` | String | 模态状态：`both` / `text_only` / `image_only` |
| `created_at` | ISODate | 创建时间 |

#### 检测任务集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `task_id` | ObjectId | 任务唯一 ID |
| `user_id` | ObjectId | 发起用户 |
| `news_id` | ObjectId | 关联新闻 |
| `task_type` | String | `single` / `batch` |
| `status` | String | `pending` / `processing` / `completed` / `failed` |
| `created_at` | ISODate | 创建时间 |
| `completed_at` | ISODate | 完成时间 |

#### 检测结果集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `result_id` | ObjectId | 结果唯一 ID |
| `task_id` | ObjectId | 关联任务 |
| `label` | String | `real` / `fake` |
| `fake_prob` | Double | 虚假概率（0-1） |
| `real_prob` | Double | 真实概率（0-1） |
| `confidence` | Double | 置信度 |
| `feature_scores` | Object | 特征分数（见下方 JSON） |
| `reasons` | Object | 支持判定的理由（见下方 JSON） |
| `details` | Object | 详细分析维度（见下方 JSON） |
| `risk_warning` | String | 风险提示信息 |
| `created_at` | ISODate | 创建时间 |

`feature_scores` 结构：

```json
{
  "text_score": 0.75,
  "image_score": 0.88,
  "shared_score": 0.79,
  "specific_text_score": 0.72,
  "specific_image_score": 0.85
}
```

`reasons` 结构：

```json
{
  "fake_reasons": ["缺乏细节", "情感化语言", "内容矛盾"],
  "real_reasons": ["来源可靠", "信息一致"],
  "uncertain_factors": ["图片清晰度不足"]
}
```

`details` 结构：

```json
{
  "text_pattern": "文本包含大量感叹号和绝对化表述...",
  "sentence_structure": "句式单一，缺乏引用和数据支撑...",
  "lexical_choice": "使用'震惊''紧急'等煽动性词汇...",
  "information_consistency": "标题与正文存在事实性矛盾...",
  "source_reliability": "来源媒体未在可信媒体数据库中...",
  "image_analysis": "图片元数据显示修改痕迹..."
}
```

### 6.3 前端页面规格

| 页面 | 功能 | 关键展示元素 |
|------|------|------------|
| 首页 | 平台介绍与功能导航 | 导航栏、功能入口 |
| 登录/注册 | Token 验证机制 | 表单 |
| 单条检测 | 文本粘贴 + 图片上传（均可选） | 文本框、图片上传区、模态状态指示 |
| 检测结果 | 实时结果反馈 | 虚假概率红色进度条、真实概率绿色进度条、理由列表、免责声明 |
| 详细分析 | 深度分析展示 | 文本模式/句子结构/词汇选择/信息一致性/图片分析 各项可"查看详情" |
| 批量检测 | 多文件上传 | 上传区、批次状态、结果汇总 |
| 统计分析 | 数据可视化 | 新闻类型分布饼图、媒体来源占比饼图、历史检测趋势折线图 |
| 历史记录 | 检测记录查询 | 时间筛选、删除功能、表格 |
| 用户中心 | 个人信息 | 权限控制 |

### 6.4 API

```
POST   /api/v1/fakenews/detect                 单条检测（文本+可选图片）
POST   /api/v1/fakenews/detect/batch            批量检测

GET    /api/v1/fakenews/tasks/{task_id}          查询任务状态
GET    /api/v1/fakenews/results/{task_id}        获取检测结果

GET    /api/v1/fakenews/history                  历史记录列表（支持时间筛选）
DELETE /api/v1/fakenews/history/{result_id}      删除历史记录

GET    /api/v1/fakenews/stats                    统计分析（类型分布、来源占比、趋势）
```

---

## 7. 模块 C：上市公司财务舞弊识别

### 7.1 技术摘要

| 项目 | 说明 |
|------|------|
| 前端 | HTML5/CSS3/JavaScript + ECharts |
| 后端 | Flask + PyTorch（DAMF 模型 Mock） |
| 数据库 | MongoDB + GridFS（PDF 存储） |
| 核心模型 | GLM4-9B（LoRA 微调，原理性说明生成）+ BERT（语义编码）+ DAMF（双层注意力融合，7组财务指标+章节文本） |

### 7.2 数据字典

#### 表 5-1：用户集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `user_id` | ObjectId | 用户唯一 ID (PK) |
| `username` | String | 用户名 |
| `password_hash` | String | Bcrypt 加密密码 |
| `email` | String | 邮箱 |
| `role` | String | 权限（管理员/审计员） |
| `created_at` | ISODate | 创建时间 |

> 安全策略：5次失败登录锁定5分钟，SMTP 邮箱激活

#### 表 5-2：财报信息集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `report_id` | ObjectId | 财报唯一 ID (PK) |
| `security_code` | String | 证券代码 |
| `security_name` | String | 证券简称 |
| `industry_type` | String | CSRC 行业分类 |
| `report_year` | Number | 会计年度 |
| `pdf_file_id` | ObjectId | PDF 文件 GridFS 存储 ID |
| `uploaded_at` | ISODate | 上传时间 |

#### 表 5-3：财务指标集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `id` | ObjectId | 唯一 ID |
| `report_id` | ObjectId | 关联财报 ID |
| `development_indicators` | Object | 发展能力：总资产增长率、净利润增长率、利润总额增长率、所有者权益增长率 |
| `profitability_indicators` | Object | 盈利能力：资产报酬率、总资产净利润率、净资产收益率、营业毛利率、营业净利率、销售费用率 |
| `operation_indicators` | Object | 营运能力：应收账款周转率、存货周转率、流动资产周转率、固定资产周转率、总资产周转率 |
| `solvency_indicators` | Object | 偿债能力：流动比率、速动比率、现金比率、资产负债率、权益乘数 |
| `risk_indicators` | Object | 风险水平：财务杠杆、经营杠杆 |
| `ownership_indicators` | Object | 股权结构：管理层持股比例、董事长持股比例、股权赫芬达尔指数、股权制衡度、第一大股东持股比例、股东总数、国有股比例 |
| `governance_indicators` | Object | 治理结构：管理层总薪酬、独立董事比例、两职合一、监事会持股比例 |
| `created_at` | ISODate | 创建时间 |

#### 表 5-4：章节文本集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `txt_id` | ObjectId | 唯一 ID |
| `report_id` | ObjectId | 关联财报 ID |
| `chapter_type` | String | 章节类型：`MD&A` / `审计意见` / `重要事项` |
| `content` | String | 提取的结构化文本 |
| `extracted_at` | ISODate | 提取时间 |

#### 表 5-5：原理性说明集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `logic_id` | ObjectId | 唯一 ID |
| `report_id` | ObjectId | 关联财报 ID |
| `model_name` | String | 推理模型（GPT-4 Turbo / Claude 3.5 / DeepSeek / 文心一言） |
| `logic_content` | String | 生成的原理性说明文本 |
| `prompt_version` | String | Prompt 版本号 |
| `generate_time` | ISODate | 生成时间 |

#### 表 5-6：舞弊判别结果集合

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `result_id` | ObjectId | 唯一 ID (PK) |
| `report_id` | ObjectId | 关联财报 ID |
| `method_type` | String | 判别方法：`LLM-CoT` / `DAMF-Hybrid` |
| `risk_label` | String | 风险标签：`Normal` / `High Risk` |
| `confidence` | Double | 风险置信度（0-1）（扩展字段） |
| `rationale` | String | 判别理由文本（LLM 生成或 Mock）（扩展字段） |

> 论文原表仅含前4个字段。`confidence` 和 `rationale` 为扩展字段：前者支持双路径对比展示，后者保留 LLM-CoT 的可解释性输出。

### 7.3 LLM 原理性说明生成（Real）

**输入**：
- 目标企业：`security_code` + `security_name` + `report_year`
- 章节选择：`chapter_type[]`（MD&A / 审计意见 / 重要事项）
- 推理模型选择：`model_name`

**分析维度**：
- 营收增长与现金流背离分析
- 存货周转异常评估
- 关联交易商业实质核查
- 平滑利润识别
- 虚增收入信号检测

**输出**：
- `logic_content`：可解释的审计逻辑说明
- 打字机式动态渲染展示
- 支持导出 Word 格式审计报告

### 7.4 舞弊判别决策（双路径）

| 路径 | 策略 | 输入 | 输出 |
|------|------|------|------|
| 路径 1：LLM-CoT | **Real** | `logic_content` + 财务报表摘要 | `risk_label` + `confidence` + `rationale` |
| 路径 2：DAMF-Hybrid | **Mock** | 文本 embedding + 财务指标标准化张量 | `risk_label` + `confidence` |

### 7.5 前端页面规格

| 页面 | 功能 | 关键展示元素 |
|------|------|------------|
| 登录注册 | 身份验证、邮箱激活 | 表单、5次锁定提示 |
| 财报管理 | 多维检索（证券简称/代码/行业/审计意见类型） | 搜索面板、行业分布动态环形饼图（ECharts）、库存监控 |
| 数据预处理 | PDF 上传解析、XLSX 指标上传、章节提取 | 实时进度条、动态日志回显 |
| 原理性说明 | LLM 驱动分析、模型选择、章节精选 | 打字机式动态渲染、Word 导出按钮 |
| 舞弊判别 | 双路径判别对比 | 实时进度、LLM-CoT 结论 vs DAMF 结论、风险标签 |
| 结果导出 | 审计报告生成 | Word/PDF 导出 |

### 7.6 API

```
POST   /api/v1/fraud/reports/upload                      上传 PDF（GridFS）
POST   /api/v1/fraud/reports/{report_id}/upload-indicators  上传 XLSX 财务指标
POST   /api/v1/fraud/reports/{report_id}/extract-chapters   抽取章节文本（异步）

POST   /api/v1/fraud/reports/{report_id}/generate-logic     LLM 原理性说明 (Real)
POST   /api/v1/fraud/reports/{report_id}/classify/llm       LLM-CoT 判别 (Real)
POST   /api/v1/fraud/reports/{report_id}/classify/damf      DAMF 判别 (Mock)

GET    /api/v1/fraud/reports                                财报列表（多维检索）
GET    /api/v1/fraud/reports/{report_id}                    财报详情
GET    /api/v1/fraud/results                                判别结果列表
GET    /api/v1/fraud/results/{result_id}                    结果详情

POST   /api/v1/fraud/results/{result_id}/export             导出审计报告（Word/PDF）

GET    /api/v1/fraud/stats/industry-distribution            行业分布统计
GET    /api/v1/fraud/stats/risk-overview                    风险概览
```

---

## 8. 认证模块

```
POST   /api/v1/auth/register     注册（用户名+密码+邮箱）
POST   /api/v1/auth/login        登录 → 返回 JWT access_token
POST   /api/v1/auth/logout       登出（清除会话）
GET    /api/v1/auth/profile      当前用户信息
PUT    /api/v1/auth/profile      更新个人信息
```

---

## 9. 平台级页面

| 页面 | 说明 |
|------|------|
| 登录/注册 | 统一入口 |
| 首页仪表盘 | 三模块入口卡片 + 最近任务 |
| 任务中心 | 跨模块任务状态、历史、导出 |
| 用户中心 | 资料、Token、角色 |

**建议演示路径**：
1. 登录 → 首页 → 选择模块
2. 上传/选择样本 → 触发完整检测流程
3. 查看结果详情（图谱/理由/分数/分析维度）
4. 导出报告
5. 人工复核（谣言）或双路径对比（财务）

---

## 10. 性能与安全需求

| 指标 | 要求 |
|------|------|
| 单次检测响应 | < 5秒（Mock 部分） |
| LLM 调用响应 | < 30秒（Real 部分，异步+进度反馈） |
| 并发 | ≥ 50 请求 |
| 传输 | HTTPS 加密 |
| 认证 | JWT Token |
| 输入校验 | 请求格式校验 + 安全过滤 |

---

## 11. 待确认与补充清单

- [x] ~~谣言模块 Prompt 1-6 的逐字模板~~ → 已获取，见附录 A
- [x] ~~财务指标 7 组的具体子指标名称~~ → 已补入表 5-3
- [x] ~~表 5-6 是否需要扩展~~ → 确认扩展 `confidence` + `rationale`
- [ ] 财务模块 LLM-CoT 判别的 Prompt 结构（原理性说明生成的 Prompt 已有，CoT 判别的 Prompt 待确认）
- [ ] 虚假新闻模块检测结果 `details` 字段最终确认（当前基于文档描述补齐，原文表格为图片）
- [ ] 财务模块原理性说明的 Prompt 模板（MD&A 分析维度：情感语调、文本可读性、陈述明确性）

---

## 附录 A：谣言检测 LLM Prompt 模板（v1）

### 阶段一：核心事实与内容审查

**Prompt 1 — 来源与背景信息分析**
- 角色：事实核查专家
- 分析维度：来源审查 → 背景核查 → 综合评估
- 输入：帖子内容 (C)
- 输出：`{ "analysis_rationale": "R1" }`

**Prompt 2 — 极端与绝对化语言识别**
- 角色：语义和话术分析专家
- 分析维度：词汇识别 → 煽动性分析 → 综合评估
- 输入：帖子内容 (C)
- 输出：`{ "analysis_rationale": "R2" }`

**Prompt 3 — 逻辑一致性与常识识别**
- 角色：逻辑分析专家
- 分析维度：论点拆解 → 逻辑审查 → 矛盾检查 → 常识比对 → 综合评估
- 输入：帖子内容 (C)
- 输出：`{ "analysis_rationale": "R3" }`

### 阶段二：用户与行为审查（依赖阶段一结果）

**Prompt 4 — 动机与意图刻画**
- 角色：网络行为和心理画像分析专家
- 分析维度：证据整合(R1-R3) → 动机推演 → 整合结论
- 输入：帖子内容 (C) + 发布者信息 (U_poster) + R1 + R2 + R3
- 输出：`{ "analysis_rationale": "R4" }`

**Prompt 5 — 情感倾向与情绪价值分析**
- 角色：情感与语义分析专家
- 分析维度：情感识别 → 价值分析 → 综合评估
- 输入：帖子内容 (C) + 发布者信息 (U_poster) + R1 + R2 + R3
- 输出：`{ "analysis_rationale": "R5" }`

**Prompt 6 — 发布者可信度分析**
- 角色：信源评估专家
- 分析维度：画像审查 → 行为-内容交叉验证 → 综合定级（高/中/低）
- 输入：帖子内容 (C) + 发布者信息 (U_poster) + R1 + R2 + R3
- 输出：`{ "analysis_rationale": "R6" }`

> 完整 Prompt 逐字模板存储于 `C:\Users\EDY\extracted_context\prompt以及R示例.txt`

---

## 附录 B：财务模块 MD&A 分析 Prompt 模板

**角色**：资深财务分析师
**分析维度**：
1. 情感语调：识别过度乐观、悲观或不合理情绪化表述
2. 文本可读性：句法复杂性、术语冗余度、逻辑连贯性
3. 陈述明确性：模糊、回避或自相矛盾的表达

**输出要求**：生成原理性说明（非直接结论），总结200字以内，基于 MD&A 文本证据。

> 完整 Prompt 模板同样存储于 `C:\Users\EDY\extracted_context\prompt以及R示例.txt`
