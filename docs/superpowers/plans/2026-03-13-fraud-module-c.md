# 模块C 财务舞弊识别 Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 `tools/fraud/` 完整后端（Flask/5003端口/12个API）+ 单文件前端（HTML+ECharts），全量 pytest 通过，前后端联调可用。

**Architecture:** 复用模块A/B（rumor/fakenews）的 Flask + Blueprint + pymongo 模式，端口5003，DB名 fraud_db。DAMF判别全部Mock，LLM原理性说明生成和LLM-CoT判别为Real（OpenRouter）。

**Tech Stack:** Flask 2.x, flask-cors 4.x（CORS(app)默认配置）, pymongo, python-dotenv, pytest, ECharts（CDN）, OpenRouter API

---

## 文件结构

```
tools/fraud/
├── index.html                       # 单文件前端，5个视图
└── backend/
    ├── app.py                       # Flask入口，CORS(app)，注册4个蓝图
    ├── config.py                    # MONGO_URI/MONGO_DB=fraud_db/PORT=5003/OPENROUTER keys
    ├── db.py                        # 直接复制 tools/fakenews/backend/db.py
    ├── utils.py                     # 直接复制 tools/fakenews/backend/utils.py
    ├── requirements.txt
    ├── .env.example
    ├── blueprints/
    │   ├── __init__.py
    │   ├── reports.py               # 财报管理 + 预处理
    │   ├── logic.py                 # 原理性说明生成 (LLM Real)
    │   ├── classify.py              # LLM-CoT + DAMF判别
    │   └── stats.py                 # 统计接口
    ├── services/
    │   ├── __init__.py
    │   ├── mock_damf.py             # 确定性hash DAMF Mock
    │   └── llm_fraud.py             # OpenRouter LLM真实调用
    └── tests/
        ├── __init__.py
        ├── test_mock_damf.py        # 8个单元测试
        ├── test_reports.py          # 10个集成测试
        ├── test_logic_classify.py   # 8个集成测试
        └── test_stats.py            # 4个统计测试
```

---

## API 规范（12个接口）

```
POST   /api/v1/fraud/reports/upload                        上传财报元数据（JSON，模拟PDF）
POST   /api/v1/fraud/reports/{report_id}/upload-indicators  上传财务指标（7组JSON）
POST   /api/v1/fraud/reports/{report_id}/extract-chapters   章节提取（Mock异步，立即返回task_id）

POST   /api/v1/fraud/reports/{report_id}/generate-logic     LLM原理性说明生成 (Real)
POST   /api/v1/fraud/reports/{report_id}/classify/llm       LLM-CoT判别 (Real)
POST   /api/v1/fraud/reports/{report_id}/classify/damf      DAMF判别 (Mock)

GET    /api/v1/fraud/reports                                财报列表（多维检索：security_name/code/industry）
GET    /api/v1/fraud/reports/{report_id}                    财报详情（含indicators+chapters+results）
GET    /api/v1/fraud/results                                判别结果列表（分页+筛选）
GET    /api/v1/fraud/results/{result_id}                    结果详情

GET    /api/v1/fraud/stats/industry-distribution            行业分布统计（ECharts环形图数据）
GET    /api/v1/fraud/stats/risk-overview                    风险概览（总数/高风险数/正常数/趋势）
```

## 关键数据结构

**report文档（MongoDB collection: reports）：**
```json
{
  "report_id": "uuid",
  "security_code": "600000",
  "security_name": "浦发银行",
  "industry_type": "金融业",
  "report_year": 2023,
  "pdf_file_id": null,
  "uploaded_at": "ISODate",
  "indicators": { ... },
  "chapters": [ ... ]
}
```

**fraud_result文档（MongoDB collection: fraud_results）：**
```json
{
  "result_id": "uuid",
  "report_id": "uuid",
  "method_type": "LLM-CoT | DAMF-Hybrid",
  "risk_label": "Normal | High Risk",
  "confidence": 0.85,
  "rationale": "LLM生成或Mock理由文本",
  "logic_content": "原理性说明文本（LLM-CoT时从logic集合关联）",
  "model_name": "qwen/qwen2.5-72b-instruct:free",
  "llm_used": true,
  "created_at": "ISODate"
}
```

**logic文档（MongoDB collection: logic_items）：**
```json
{
  "logic_id": "uuid",
  "report_id": "uuid",
  "model_name": "qwen/qwen2.5-72b-instruct:free",
  "logic_content": "原理性说明文本（5维度分析）",
  "prompt_version": "v1",
  "generate_time": "ISODate"
}
```

## Mock设计（mock_damf.py）

```python
h = stable_hash(report_id + "|DAMF")
risk_label = ["Normal", "High Risk"][h % 3 != 0]  # 约1/3高风险
confidence = round(0.60 + (h % 380) / 1000, 4)   # 0.60~0.98
rationale = RATIONALE_POOL[h % len(RATIONALE_POOL)]
# 7组财务指标各维度评分
indicator_scores = { "发展能力": round(0.3 + (h % 700)/1000, 2), ... }
```

## LLM设计（llm_fraud.py）

**原理性说明生成：** 使用 `qwen/qwen2.5-72b-instruct:free`（免费，文本推理足够）

**Prompt模板：**
```
你是一个专业的财务审计AI。请对以下上市公司财务报告进行深度原理性说明分析。

公司：{security_name}（{security_code}），{industry_type}，{report_year}年报
章节内容：{chapter_content}

请从以下5个维度进行分析：
1. 营收增长与现金流背离分析
2. 存货周转异常评估
3. 关联交易商业实质核查
4. 平滑利润识别
5. 虚增收入信号检测

输出要求：详细的逻辑推演说明，面向审计专业人员，约500-800字。
```

**LLM-CoT判别Prompt：**
```
你是一个专业的财务舞弊识别AI。基于以下原理性说明和财务摘要，进行链式推理后输出判别结论。

原理性说明：{logic_content}
财务指标摘要：{indicators_summary}

请严格输出JSON格式：
{
  "risk_label": "Normal" 或 "High Risk",
  "confidence": 0~1的小数,
  "rationale": "判别理由（2-3句话）"
}
```

---

## 任务分解

### 任务1：基础设施层
**文件：** app.py, config.py, db.py(复制), utils.py(复制), requirements.txt, .env.example
**验收：** `python -c "from app import create_app; create_app(); print('OK')"`

**config.py 内容：**
```python
import os
from dotenv import load_dotenv
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB  = os.getenv("MONGO_DB", "fraud_db")
PORT = int(os.getenv("PORT", 5003))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_TEXT_MODEL = os.getenv("OPENROUTER_TEXT_MODEL", "qwen/qwen2.5-72b-instruct:free")
```

**app.py 内容：**
```python
from flask import Flask, jsonify
from flask_cors import CORS
from config import PORT
from utils import make_err

def create_app():
    app = Flask(__name__)
    CORS(app)

    from blueprints.reports import reports_bp
    from blueprints.logic import logic_bp
    from blueprints.classify import classify_bp
    from blueprints.stats import stats_bp

    app.register_blueprint(reports_bp, url_prefix="/api/v1/fraud")
    app.register_blueprint(logic_bp,   url_prefix="/api/v1/fraud")
    app.register_blueprint(classify_bp, url_prefix="/api/v1/fraud")
    app.register_blueprint(stats_bp,   url_prefix="/api/v1/fraud")

    @app.errorhandler(404)
    def not_found(e):
        return jsonify(make_err(40401, "resource not found")), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify(make_err(50001, str(e))), 500

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=PORT, debug=True)
```

**.env.example：**
```
MONGO_URI=mongodb://localhost:27017
MONGO_DB=fraud_db
PORT=5003
FRONTEND_ORIGIN=*
OPENROUTER_API_KEY=sk-or-v1-your-key-here
OPENROUTER_TEXT_MODEL=qwen/qwen2.5-72b-instruct:free
```

**requirements.txt：**
```
flask>=2.3
flask-cors>=4.0
pymongo>=4.6
python-dotenv>=1.0
pytest>=7.0
requests>=2.31
```

### 任务2：Mock DAMF服务（TDD）
**先写测试** `tests/test_mock_damf.py`（8个用例），再实现 `services/mock_damf.py`

**测试内容：**
- `test_deterministic` 同report_id两次结果完全相同
- `test_risk_label_in_enum` risk_label in ["Normal", "High Risk"]
- `test_confidence_range` 0.60 ≤ confidence ≤ 0.99
- `test_rationale_is_string` rationale是非空字符串
- `test_indicator_scores_7_groups` 返回7个指标组评分
- `test_different_ids_may_differ` 两个不同id可能结果不同
- `test_method_type_is_damf` method_type == "DAMF-Hybrid"
- `test_llm_used_false` llm_used == False

**mock_damf.py 数据：**
```python
RATIONALE_POOL = [
    "财务指标显示企业整体经营稳健，盈利能力与现金流协调，未发现显著舞弊特征",
    "发展能力指标增速平稳，无异常波动，存货周转率正常",
    "营运能力指标处于行业合理区间，应收账款周转率无异常",
    "偿债能力指标显示短期流动性充足，资产负债结构合理",
    "股权结构较为分散，治理结构完善，独立董事比例符合监管要求",
    "盈利能力指标存在一定波动，建议关注营业净利率变化趋势",
    "存货增速与营收增速出现背离，需关注存货减值风险",
    "应收账款余额增速显著高于营收增速，存在潜在坏账风险",
    "财务杠杆水平较高，流动比率偏低，短期偿债压力较大",
    "管理层持股比例异常集中，股权制衡度不足，公司治理存在风险",
]
```

### 任务3：财报管理接口（TDD）
**先写测试** `tests/test_reports.py`（10个用例），再实现 `blueprints/reports.py`

**测试内容：**
- `test_upload_report_ok` POST /reports/upload → 201，含report_id
- `test_upload_report_missing_field` 缺security_code → 400
- `test_upload_indicators_ok` POST /reports/{id}/upload-indicators → 200
- `test_upload_indicators_missing_report` 不存在report_id → 404
- `test_extract_chapters_ok` POST /reports/{id}/extract-chapters → 202，含task_id
- `test_list_reports_ok` GET /reports → 200，data.items是list
- `test_list_reports_search` GET /reports?security_name=XX → 过滤结果
- `test_get_report_ok` GET /reports/{id} → 200，含report详情
- `test_get_report_not_found` 不存在id → 404
- `test_list_reports_pagination` page/page_size参数有效

**blueprints/reports.py 关键实现：**
- `POST /reports/upload`：解析security_code/security_name/industry_type/report_year，生成report_id(uuid)，insert到reports集合
- `POST /reports/{id}/upload-indicators`：接收7组财务指标JSON，update到report文档
- `POST /reports/{id}/extract-chapters`：Mock章节提取，从request body的chapter_types选择预置文本，存入chapters集合，立即返回
- `GET /reports`：支持?security_name=&security_code=&industry_type=&page=&page_size=
- `GET /reports/{id}`：返回report + indicators + chapters

**章节Mock文本池（按类型）：**
```python
CHAPTER_CONTENT = {
    "MD&A": "本年度公司营业收入同比增长12.3%，主要得益于核心业务拓展...",
    "审计意见": "我们认为，上述财务报表在所有重大方面按照企业会计准则的规定公允反映了...",
    "重要事项": "本年度公司完成重大资产重组事项，收购标的资产评估值约15亿元..."
}
```

### 任务4：LLM原理性说明 + 分类接口（TDD）
**先写测试** `tests/test_logic_classify.py`（8个用例），再实现 `blueprints/logic.py` + `blueprints/classify.py` + `services/llm_fraud.py`

**测试内容：**
- `test_generate_logic_ok_mock` 无API key时回退mock → 200，含logic_content
- `test_generate_logic_missing_report` 不存在report_id → 404
- `test_classify_llm_ok_mock` 无API key时回退mock → 200，含risk_label/confidence/rationale
- `test_classify_llm_missing_report` → 404
- `test_classify_damf_ok` POST /classify/damf → 200，含risk_label/method_type
- `test_classify_damf_missing_report` → 404
- `test_list_results_ok` GET /results → 200，data.items是list
- `test_get_result_ok` GET /results/{id} → 200

**llm_fraud.py 设计：**
```python
OPENROUTER_API = "https://openrouter.ai/api/v1/chat/completions"

def generate_logic(report: dict, chapter_types: list) -> dict:
    """生成原理性说明。失败时回退mock。"""
    if not OPENROUTER_API_KEY:
        return _mock_logic(report)
    # 构建prompt，调用API，解析文本响应
    # 返回 {"logic_content": "...", "model_name": MODEL, "llm_used": True}

def classify_llm_cot(report: dict, logic_content: str) -> dict:
    """LLM-CoT判别。失败时回退mock。"""
    if not OPENROUTER_API_KEY:
        return _mock_cot(report)
    # 构建CoT prompt，要求输出JSON
    # 返回 {"risk_label": "Normal|High Risk", "confidence": 0.xx, "rationale": "...", "llm_used": True}
```

### 任务5：统计接口（TDD）
**先写测试** `tests/test_stats.py`（4个用例），再实现 `blueprints/stats.py`

**测试内容：**
- `test_industry_distribution_ok` GET /stats/industry-distribution → 200，data是list of {name, value}
- `test_industry_distribution_empty` 空库时返回空list
- `test_risk_overview_ok` GET /stats/risk-overview → 含total/high_risk_count/normal_count/high_risk_rate
- `test_risk_overview_daily_trend` daily_trend是7元素list

### 任务6：前端HTML（5个视图）
**使用 `frontend-design` skill 生成，整体风格参照 `tools/rumor/index.html` 和 `tools/fakenews/index.html`**
**深色科技感金融主题，主色调 #f59e0b（金融金色）或 #00d4ff（科技蓝）**

**5个视图：**
1. **财报管理（REPORTS）**：多维检索（简称/代码/行业）+ 列表表格 + 上传按钮 + 行业分布ECharts环形图
2. **数据预处理（PREPROCESS）**：选择财报 → 上传财务指标XLSX（模拟JSON）→ 选择章节类型 → 提取进度条
3. **原理性说明（LOGIC）**：选择财报 + 模型选择（dropdown）+ 章节选择 → 点击生成 → 打字机式渲染 + 导出按钮
4. **舞弊判别（CLASSIFY）**：选择财报 → 双路径并排：LLM-CoT vs DAMF → 风险标签（红/绿）+ 置信度 + 理由
5. **结果统计（STATS）**：4个KPI卡片 + 环形图（行业分布）+ 柱状图（风险分布）+ 折线图（7天趋势）

**API BASE：http://localhost:5003/api/v1/fraud**

---

## 全量测试验收

```bash
cd tools/fraud/backend
python -m pytest tests/ -v --tb=short
# 预期：~30个测试全部通过，不依赖真实MongoDB
```

## 启动方式

```bash
cd tools/fraud/backend
python -m venv .venv
.venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env  # 填入OPENROUTER_API_KEY
python app.py         # 监听 http://0.0.0.0:5003

# 前端
cd tools/fraud
python -m http.server 8082
```

## devlog更新规范

每个节点完成后在 `tasks/devlog.md` 追加：
```
### 2026-03-13 模块C [节点名] [动作摘要]
```

---

## 关键参考文件

- `tools/fakenews/backend/db.py` — 直接复制
- `tools/fakenews/backend/utils.py` — 直接复制
- `tools/fakenews/backend/tests/test_mock_detect.py` — pytest fixture结构参考
- `tools/fakenews/backend/blueprints/detect.py` — 蓝图实现范式
- `tools/fakenews/backend/services/llm_multimodal.py` — LLM调用模式参考（OpenRouter）
- `tools/rumor/index.html` 和 `tools/fakenews/index.html` — 前端风格参考

## 重要注意事项

1. **patch路径**：测试中用 `patch("blueprints.reports.get_db")` 而非 `patch("db.get_db")`
2. **CORS**：只用 `CORS(app)`，不传任何参数
3. **LLM fallback**：API key为空或调用失败时，返回确定性mock，同时设置 `llm_used: False`
4. **端口5003**：不要与模块A(5001)、B(5002)冲突
5. **前端API BASE**：`http://localhost:5003/api/v1/fraud`
6. **OpenRouter模型**：文本推理使用 `qwen/qwen2.5-72b-instruct:free`（免费且质量好）
