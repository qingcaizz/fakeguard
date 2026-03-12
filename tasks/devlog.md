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
