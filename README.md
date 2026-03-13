# Verifai

> AI-powered misinformation detection platform

集谣言溯源、虚假新闻核查、财务舞弊识别于一体的多模态智能检测平台。

---

## 模块

| 模块 | 端口 | 说明 |
|------|------|------|
| **RumorRadar** | 前端 8081 / 后端 5001 | 谣言传播图预测 + LLM 六维分析 + 人工复核 |
| **NewsScope** | 前端 8082 / 后端 5002 | 文本/图文多模态虚假新闻检测 + 批量处理 |
| **LedgerHound** | 前端 8083 / 后端 5003 | 财报章节提取 + LLM-CoT + DAMF 双路径舞弊识别 |

---

## 环境要求

- Python 3.10+
- MongoDB 5.0+
- 现代浏览器（Chrome / Edge）

---

## 快速启动

**1. 配置环境变量**

每个模块的 `backend/` 目录下有 `.env.example`，复制并填写：

```bash
cp tools/rumor/backend/.env.example    tools/rumor/backend/.env
cp tools/fakenews/backend/.env.example tools/fakenews/backend/.env
cp tools/fraud/backend/.env.example    tools/fraud/backend/.env
```

在 `.env` 中填入：
- `OPENROUTER_API_KEY` — [OpenRouter](https://openrouter.ai) API Key
- `MONGO_URI` — MongoDB 连接地址（默认 `mongodb://localhost:27017`）

**2. 安装依赖**

```bash
cd tools/rumor/backend   && pip install -r requirements.txt
cd tools/fakenews/backend && pip install -r requirements.txt
cd tools/fraud/backend   && pip install -r requirements.txt
```

**3. 启动服务**

```bash
# 后端（三个终端分别运行）
cd tools/rumor/backend    && python app.py
cd tools/fakenews/backend && python app.py
cd tools/fraud/backend    && python app.py

# 前端（三个终端分别运行）
cd tools/rumor    && python -m http.server 8081
cd tools/fakenews && python -m http.server 8082
cd tools/fraud    && python -m http.server 8083

# 平台入口
cd platform && python -m http.server 8080
```

**4. 访问**

打开 http://localhost:8080

---

## 技术栈

- **前端**：原生 HTML/CSS/JS 单文件 SPA，D3.js 可视化，SheetJS Excel 解析
- **后端**：Flask + PyMongo，Blueprint 模块化路由
- **AI**：OpenRouter API（LLM 推理）、多模态视觉模型
- **存储**：MongoDB
