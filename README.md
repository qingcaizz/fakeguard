# Verifai

**AI-powered misinformation & financial fraud detection platform**

> 集谣言溯源、虚假新闻核查、财务舞弊识别于一体的多模态智能检测平台。融合图神经网络、多模态视觉模型与 LLM 推理链，覆盖社交媒体到资本市场的多维度信息核查场景。

---

## 平台概览

![Platform Dashboard](docs/screenshots/platform.png)

平台仪表盘整合三大检测模块，实时展示检测次数、LLM 调用量、平均响应时长等核心指标。

---

## 模块介绍

### 🔴 RumorRadar — 谣言早期检测与传播溯源

> 基于异构传播图神经网络（HeGAN + GraphSAGE + H-GAT）的社交媒体谣言早期识别系统

**核心能力：**
- 📥 JSON/CSV 数据批量接入，支持流数据 API 配置
- 🕸️ D3.js 动态传播图可视化（节点扩散动效，20+ 节点实时渲染）
- 🤖 LLM 六维多阶段分析（传播速度 / 情感极性 / 信源可信度 / 实体一致性 / 时间线 / 语言特征）
- 📊 风险仪表盘（评分 0~1，阈值预警）
- ✅ 人工复核工作流（待确认 → 真谣言 / 已辟谣 / 未证实）

| 数据接入 | 传播图预测 |
|---------|----------|
| ![RumorRadar Ingest](docs/screenshots/rumor-radar-ingest.png) | ![RumorRadar Propagation](docs/screenshots/rumor-radar-propagation.png) |

---

### 🔵 NewsScope — 多模态虚假新闻检测

> 融合文本与图像的跨模态虚假新闻识别与溯源系统（MCL-MFND + BERT-768 + ViT-768 + TAR-ML）

**核心能力：**
- 📝 单条文本检测，输出真实度评分与分类依据
- 🖼️ 图文多模态联合检测，图像内容独立分析
- 📋 批量任务队列，支持多条并发提交
- 📈 统计面板：虚假率趋势、检测历史管理

![NewsScope Detection](docs/screenshots/newsscope-detect.png)

---

### 🟡 LedgerHound — 财务舞弊智能识别

> 基于双层注意力机制的上市公司财务报告舞弊智能识别平台（Bloomberg 金融终端风格）

**核心能力：**
- 📂 财报管理：上传、检索、行业分类、年度筛选
- 🔬 PREPROCESS：Excel 财务指标解析（36 列自动对齐），章节提取（MD&A / 审计意见）
- 🧠 LOGIC：LLM 原理性说明，自然语言解读财务异常逻辑
- ⚡ CLASSIFY 双路径判别：
  - **LLM-CoT**：Chain-of-Thought 推理链，逐步分析舞弊信号
  - **DAMF-Hybrid**：深度注意力多特征融合神经网络
- 📊 STATS：行业分布、LLM vs DAMF 结果对比、七日风险趋势

| 财报管理 | 统计分析 |
|---------|---------|
| ![LedgerHound Reports](docs/screenshots/ledgerhound-reports.png) | ![LedgerHound Stats](docs/screenshots/ledgerhound-stats.png) |

---

## 技术栈

| 层次 | 技术 |
|------|------|
| 前端 | 原生 HTML/CSS/JS 单文件 SPA，D3.js，SheetJS |
| 后端 | Python Flask，Blueprint 模块化路由 |
| AI 推理 | OpenRouter API（LLM-CoT），多模态视觉模型（ViT） |
| 存储 | MongoDB |
| 部署 | 本地多端口独立服务（无框架依赖） |

---

## 快速启动

**1. 克隆项目**

```bash
git clone https://github.com/qingcaizz/verifai.git
cd verifai
```

**2. 配置环境变量**

```bash
cp tools/rumor/backend/.env.example    tools/rumor/backend/.env
cp tools/fakenews/backend/.env.example tools/fakenews/backend/.env
cp tools/fraud/backend/.env.example    tools/fraud/backend/.env
```

编辑每个 `.env`，填入：
- `OPENROUTER_API_KEY` — 从 [openrouter.ai](https://openrouter.ai) 获取
- `MONGO_URI` — MongoDB 连接地址（默认 `mongodb://localhost:27017`）

**3. 安装依赖**

```bash
cd tools/rumor/backend    && pip install -r requirements.txt && cd ../../..
cd tools/fakenews/backend && pip install -r requirements.txt && cd ../../..
cd tools/fraud/backend    && pip install -r requirements.txt && cd ../../..
```

**4. 启动所有服务**

```bash
# 后端（三个终端）
cd tools/rumor/backend    && python app.py     # :5001
cd tools/fakenews/backend && python app.py     # :5002
cd tools/fraud/backend    && python app.py     # :5003

# 前端（三个终端）
cd tools/rumor    && python -m http.server 8081
cd tools/fakenews && python -m http.server 8082
cd tools/fraud    && python -m http.server 8083

# 平台入口
cd platform && python -m http.server 8080
```

**5. 打开浏览器**

```
http://localhost:8080
```

---

## 环境要求

- Python 3.10+
- MongoDB 5.0+（本地运行）
- 现代浏览器（Chrome / Edge）
