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
