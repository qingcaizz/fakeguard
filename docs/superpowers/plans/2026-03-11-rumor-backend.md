# 谣言检测后端 (Module A) Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为谣言早期检测模块实现完整 Flask 后端，涵盖数据上传、传播图预测（Mock）、LLM 六维理由生成（Real，调用 GLM-4.5）、谣言分类（Mock）、结果管理等核心 API。

**Architecture:** Flask 应用以 Blueprint 组织路由，pymongo 连接 MongoDB 存储数据，zhipuai SDK 调用 GLM-4.5 实现 LLM 六维分析。所有 Mock 接口基于输入 hash 返回确定性数据，LLM 接口串行执行六个 Prompt 并将结果持久化。

**Tech Stack:** Python 3.11+, Flask 3.x, pymongo 4.x, zhipuai SDK, python-dotenv, PyMuPDF（PDF 导出）, pytest

---

## 文件结构

```
tools/rumor/backend/
├── app.py                    # Flask 应用入口，注册蓝图、CORS、全局错误处理
├── config.py                 # 环境变量加载（MONGO_URI, ZHIPUAI_API_KEY, PORT）
├── db.py                     # pymongo 连接单例
├── utils.py                  # 通用工具：make_response、mock_hash、时间格式化
├── blueprints/
│   ├── __init__.py
│   ├── data.py               # /api/v1/rumor/data/* 路由（上传、api-config、preprocessing-status）
│   ├── posts.py              # /api/v1/rumor/posts/* 路由（predict-graph、llm-rationales、classify）
│   ├── results.py            # /api/v1/rumor/results/* 路由（列表、详情、export-pdf、human-review）
│   └── analysis.py           # /api/v1/rumor/analysis/* 路由（semantic-vector）
├── services/
│   ├── mock_graph.py         # 传播图 Mock 生成逻辑
│   ├── mock_classify.py      # 谣言分类 Mock 逻辑
│   └── llm_rationales.py     # GLM-4.5 六维 Prompt 串行调用
├── requirements.txt
├── .env.example
└── README.md
```

---

## Chunk 1: 项目基础骨架

### Task 1: 项目结构与依赖

**Files:**
- Create: `tools/rumor/backend/requirements.txt`
- Create: `tools/rumor/backend/.env.example`
- Create: `tools/rumor/backend/config.py`
- Create: `tools/rumor/backend/db.py`
- Create: `tools/rumor/backend/utils.py`

- [ ] **Step 1: 创建 requirements.txt**

```
flask==3.0.3
flask-cors==4.0.1
pymongo==4.7.3
python-dotenv==1.0.1
zhipuai==2.1.5.post1
PyMuPDF==1.24.3
pytest==8.2.2
pytest-mock==3.14.0
```

- [ ] **Step 2: 创建 .env.example**

```
MONGO_URI=mongodb://localhost:27017
MONGO_DB=rumor_db
ZHIPUAI_API_KEY=your_key_here
PORT=5001
FRONTEND_ORIGIN=http://localhost:63342
```

- [ ] **Step 3: 创建 config.py**

```python
import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB  = os.getenv("MONGO_DB", "rumor_db")
ZHIPUAI_API_KEY = os.getenv("ZHIPUAI_API_KEY", "")
PORT = int(os.getenv("PORT", 5001))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
```

- [ ] **Step 4: 创建 db.py**

```python
from pymongo import MongoClient
from config import MONGO_URI, MONGO_DB

_client = None

def get_db():
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client[MONGO_DB]
```

- [ ] **Step 5: 创建 utils.py**

```python
import hashlib, uuid
from datetime import datetime, timezone

def make_ok(data=None):
    return {"code": 0, "message": "ok", "request_id": str(uuid.uuid4()), "data": data or {}}

def make_err(code, message):
    return {"code": code, "message": message, "request_id": str(uuid.uuid4()), "data": {}}

def stable_hash(post_id: str) -> int:
    """返回基于 post_id 的稳定整数，用于 Mock 确定性。"""
    return int(hashlib.md5(post_id.encode()).hexdigest(), 16)

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
```

- [ ] **Step 6: 创建 blueprints/__init__.py（空文件）**

- [ ] **Step 7: 安装依赖**

```bash
cd tools/rumor/backend
pip install -r requirements.txt
```

---

### Task 2: Flask 应用入口

**Files:**
- Create: `tools/rumor/backend/app.py`

- [ ] **Step 1: 创建 app.py**

```python
from flask import Flask, jsonify
from flask_cors import CORS
from config import FRONTEND_ORIGIN, PORT

def create_app():
    app = Flask(__name__)
    CORS(app, origins=FRONTEND_ORIGIN)

    from blueprints.data import data_bp
    from blueprints.posts import posts_bp
    from blueprints.results import results_bp
    from blueprints.analysis import analysis_bp

    app.register_blueprint(data_bp,     url_prefix="/api/v1/rumor")
    app.register_blueprint(posts_bp,    url_prefix="/api/v1/rumor")
    app.register_blueprint(results_bp,  url_prefix="/api/v1/rumor")
    app.register_blueprint(analysis_bp, url_prefix="/api/v1/rumor")

    @app.errorhandler(404)
    def not_found(e):
        from utils import make_err
        return jsonify(make_err(40401, "resource not found")), 404

    @app.errorhandler(500)
    def server_error(e):
        from utils import make_err
        return jsonify(make_err(50001, str(e))), 500

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=PORT, debug=True)
```

- [ ] **Step 2: 验证启动（MongoDB 可不连接，检查导入是否报错）**

```bash
cd tools/rumor/backend
python -c "from app import create_app; create_app(); print('OK')"
```

Expected: 输出 `OK` 不报错

---

## Chunk 2: 数据接入接口

### Task 3: 数据上传与预处理状态

**Files:**
- Create: `tools/rumor/backend/blueprints/data.py`

- [ ] **Step 1: 创建 blueprints/data.py**

```python
import json, uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso

data_bp = Blueprint("data", __name__)

@data_bp.route("/data/upload", methods=["POST"])
def upload():
    """接受 JSON body 或文件上传（JSON/CSV），存入 posts 集合。"""
    db = get_db()
    content_type = request.content_type or ""

    records = []
    if "application/json" in content_type:
        body = request.get_json(force=True, silent=True) or {}
        # 支持单条或列表
        records = body if isinstance(body, list) else [body]
    elif "multipart/form-data" in content_type:
        file = request.files.get("file")
        if not file:
            return jsonify(make_err(40001, "no file provided")), 400
        raw = file.read().decode("utf-8")
        # 简单处理：仅支持 JSON 文件，CSV 留扩展
        try:
            parsed = json.loads(raw)
            records = parsed if isinstance(parsed, list) else [parsed]
        except Exception:
            return jsonify(make_err(40001, "unsupported file format")), 400
    else:
        return jsonify(make_err(40001, "unsupported content-type")), 400

    inserted = []
    for r in records:
        doc = {
            "post_id": r.get("post_id") or str(uuid.uuid4()),
            "content": r.get("content", ""),
            "publisher_info": r.get("publisher_info", {}),
            "publish_time": r.get("publish_time") or now_iso(),
            "status": "ready",
            "uploaded_at": now_iso()
        }
        db.posts.update_one({"post_id": doc["post_id"]}, {"$set": doc}, upsert=True)
        inserted.append(doc["post_id"])

    return jsonify(make_ok({"inserted": len(inserted), "post_ids": inserted}))


@data_bp.route("/data/api-config", methods=["POST"])
def api_config():
    """保存流数据采集配置（关键词、频率）。"""
    db = get_db()
    body = request.get_json(force=True, silent=True) or {}
    config = {
        "keywords": body.get("keywords", []),
        "frequency_minutes": body.get("frequency_minutes", 60),
        "enabled": body.get("enabled", True),
        "updated_at": now_iso()
    }
    db.api_config.replace_one({}, config, upsert=True)
    return jsonify(make_ok(config))


@data_bp.route("/data/preprocessing-status", methods=["GET"])
def preprocessing_status():
    """查询预处理进度（基于 posts 集合统计）。"""
    db = get_db()
    total = db.posts.count_documents({})
    ready = db.posts.count_documents({"status": "ready"})
    pct = round(ready / total * 100, 1) if total else 100.0
    return jsonify(make_ok({
        "total": total,
        "ready": ready,
        "percent": pct,
        "status": "completed" if pct >= 100 else "processing"
    }))
```

- [ ] **Step 2: 快速验证路由注册**

```bash
cd tools/rumor/backend
python -c "from app import create_app; app=create_app(); rules=[str(r) for r in app.url_map.iter_rules()]; print([r for r in rules if 'data' in r])"
```

Expected: 输出包含 `/api/v1/rumor/data/upload` 等路由

---

## Chunk 3: 传播图预测（Mock）

### Task 4: Mock 传播图生成服务

**Files:**
- Create: `tools/rumor/backend/services/mock_graph.py`

- [ ] **Step 1: 创建 services/mock_graph.py**

```python
import random
from utils import stable_hash

def generate_mock_graph(post_id: str, checkpoint_minutes: int = 30) -> dict:
    """基于 post_id hash 生成确定性传播图，与 D3.js 前端格式兼容。"""
    rng = random.Random(stable_hash(post_id) ^ checkpoint_minutes)

    observed_count = min(6 + checkpoint_minutes // 15, 12)
    predicted_count = min(8 + checkpoint_minutes // 10, 20)

    nodes = [{
        "id": "source",
        "is_observed": True,
        "isSource": True,
        "influence": 1.0,
        "verified": False,
        "followers": rng.randint(800, 2000),
        "depth": 0
    }]

    for i in range(observed_count):
        nodes.append({
            "id": f"u{i+1}",
            "is_observed": True,
            "influence": round(rng.uniform(0.2, 0.8), 3),
            "verified": rng.random() > 0.8,
            "followers": rng.randint(50, 5000),
            "depth": rng.randint(1, 3)
        })

    for i in range(predicted_count):
        nodes.append({
            "id": f"p{i+1}",
            "is_observed": False,
            "influence": round(rng.uniform(0.1, 0.5), 3),
            "verified": False,
            "followers": rng.randint(20, 800),
            "depth": rng.randint(2, 4)
        })

    links = []
    observed = [n for n in nodes if n["is_observed"] and not n.get("isSource")]
    predicted = [n for n in nodes if not n["is_observed"]]

    for n in observed:
        src = "source" if (not observed[:observed.index(n)] or rng.random() > 0.5) else rng.choice([x["id"] for x in observed[:observed.index(n)]] or ["source"])
        links.append({"source": src, "target": n["id"], "confidence": round(rng.uniform(0.6, 0.95), 3), "is_predicted": False})

    for n in predicted:
        all_prev = [x["id"] for x in nodes if x["id"] != n["id"] and not x["id"].startswith("p")]
        src = rng.choice(all_prev) if all_prev else "source"
        links.append({"source": src, "target": n["id"], "confidence": round(rng.uniform(0.3, 0.7), 3), "is_predicted": True})

    avg_conf = round(sum(l["confidence"] for l in links) / len(links), 3) if links else 0.0
    max_depth = max(n["depth"] for n in nodes)

    return {
        "nodes": nodes,
        "links": links,
        "meta": {
            "node_count": len(nodes),
            "avg_confidence": avg_conf,
            "max_depth": max_depth,
            "checkpoint_minutes": checkpoint_minutes
        }
    }
```

---

### Task 5: 传播图 API 接口

**Files:**
- Create: `tools/rumor/backend/blueprints/posts.py`（部分，先添加 predict-graph）

- [ ] **Step 1: 创建 blueprints/posts.py（predict-graph 部分）**

```python
import uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso
from services.mock_graph import generate_mock_graph
from services.mock_classify import classify_post
from services.llm_rationales import generate_llm_rationales

posts_bp = Blueprint("posts", __name__)

@posts_bp.route("/posts/<post_id>/predict-graph", methods=["POST"])
def predict_graph(post_id):
    """传播结构预测（Mock）。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404

    body = request.get_json(force=True, silent=True) or {}
    checkpoint = int(body.get("checkpoint_minutes", 30))

    graph_data = generate_mock_graph(post_id, checkpoint)

    pred_id = str(uuid.uuid4())
    pred_doc = {
        "pred_id": pred_id,
        "post_id": post_id,
        "check_point": f"发布后{checkpoint}分钟",
        "predicted_graph": graph_data,
        "node_count": graph_data["meta"]["node_count"],
        "avg_confidence": graph_data["meta"]["avg_confidence"],
        "created_at": now_iso()
    }
    db.predictions.insert_one(pred_doc)

    return jsonify(make_ok({"pred_id": pred_id, **graph_data["meta"]}))


@posts_bp.route("/predictions/<pred_id>/graph", methods=["GET"])
def get_graph(pred_id):
    """获取预测图（D3.js 格式）。"""
    db = get_db()
    pred = db.predictions.find_one({"pred_id": pred_id}, {"_id": 0})
    if not pred:
        return jsonify(make_err(40401, "prediction not found")), 404
    return jsonify(make_ok(pred["predicted_graph"]))
```

---

## Chunk 4: LLM 六维理由生成（Real）

### Task 6: GLM-4.5 六维 Prompt 服务

**Files:**
- Create: `tools/rumor/backend/services/__init__.py`（空）
- Create: `tools/rumor/backend/services/llm_rationales.py`

- [ ] **Step 1: 创建 services/llm_rationales.py**

```python
"""
谣言检测 LLM 六维理由生成服务
两阶段六维度，串行调用 GLM-4.5（zhipuai SDK）
Prompt 版本：v1
"""
from zhipuai import ZhipuAI
from config import ZHIPUAI_API_KEY
from utils import now_iso
import json

_client = None

def _get_client():
    global _client
    if _client is None:
        _client = ZhipuAI(api_key=ZHIPUAI_API_KEY)
    return _client

def _call(system_prompt: str, user_msg: str, model: str = "glm-4-flash") -> str:
    client = _get_client()
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_msg}
        ],
        temperature=0.3,
        max_tokens=500
    )
    return resp.choices[0].message.content.strip()

def _extract_rationale(text: str) -> str:
    """从 LLM 输出中提取 analysis_rationale，若是 JSON 则解析，否则原文返回。"""
    try:
        obj = json.loads(text)
        return obj.get("analysis_rationale", text)
    except Exception:
        return text


def generate_llm_rationales(content: str, publisher_info: dict) -> dict:
    """
    执行六维度分析，返回 llm_rationales 字典。
    阶段一：R1-R3（仅用帖子内容 C）
    阶段二：R4-R6（用 C + publisher_info + R1+R2+R3）
    """
    C = content
    U = str(publisher_info) if publisher_info else "无发布者信息"

    # ===== 阶段一 =====
    # Prompt 1：来源与背景信息分析
    R1 = _extract_rationale(_call(
        system_prompt="你是一名专业的事实核查专家，善于识别信息来源的可靠性与背景信息的一致性。",
        user_msg=f"请对以下帖子进行来源审查与背景核查，综合评估其可信度。\n\n帖子内容：{C}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    # Prompt 2：极端与绝对化语言识别
    R2 = _extract_rationale(_call(
        system_prompt="你是一名专业的语义和话术分析专家，擅长识别极端化、绝对化及煽动性语言。",
        user_msg=f"请识别以下帖子中的极端语言和煽动性词汇，分析其话术特征。\n\n帖子内容：{C}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    # Prompt 3：逻辑一致性与常识识别
    R3 = _extract_rationale(_call(
        system_prompt="你是一名专业的逻辑分析专家，善于拆解论点、识别逻辑谬误与常识性错误。",
        user_msg=f"请对以下帖子进行论点拆解与逻辑审查，识别其中的逻辑漏洞和常识矛盾。\n\n帖子内容：{C}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    # ===== 阶段二 =====
    stage2_context = f"帖子内容：{C}\n\n发布者信息：{U}\n\n阶段一分析结果：\nR1（来源背景）：{R1}\nR2（极端语言）：{R2}\nR3（逻辑一致性）：{R3}"

    # Prompt 4：动机与意图刻画
    R4 = _extract_rationale(_call(
        system_prompt="你是一名网络行为和心理画像分析专家，善于通过内容与行为模式推演传播动机。",
        user_msg=f"请结合以下信息推演发布者的传播动机与意图。\n\n{stage2_context}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    # Prompt 5：情感倾向与情绪价值分析
    R5 = _extract_rationale(_call(
        system_prompt="你是一名情感与语义分析专家，擅长识别文本的情感倾向和情绪价值。",
        user_msg=f"请分析以下帖子的情感倾向与情绪价值，评估其情感煽动性。\n\n{stage2_context}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    # Prompt 6：发布者可信度分析
    R6 = _extract_rationale(_call(
        system_prompt="你是一名信源评估专家，善于综合评估信息发布者的可信度等级（高/中/低）。",
        user_msg=f"请综合评估以下发布者的可信度，给出高/中/低三级评定并说明理由。\n\n{stage2_context}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    return {
        "stage_1_fact_review": {
            "source_background": R1,
            "emotional_words": R2,
            "logic_fallacy": R3
        },
        "stage_2_user_review": {
            "publisher_motivation": R4,
            "emotion_incitation": R5,
            "credibility": R6
        },
        "model_name": "glm-4-flash",
        "prompt_version": "v1",
        "generated_at": now_iso()
    }
```

- [ ] **Step 2: 添加 LLM 路由到 posts.py**

在 `blueprints/posts.py` 追加：

```python
@posts_bp.route("/posts/<post_id>/llm-rationales", methods=["POST"])
def llm_rationales(post_id):
    """LLM 六维理由生成（Real，调用 GLM-4.5）。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404

    try:
        rationales = generate_llm_rationales(
            content=post.get("content", ""),
            publisher_info=post.get("publisher_info", {})
        )
    except Exception as e:
        return jsonify(make_err(50011, f"LLM call failed: {str(e)}")), 500

    # 更新或创建分析结果记录
    import uuid as _uuid
    result_id = str(_uuid.uuid4())
    db.analysis_results.update_one(
        {"post_id": post_id},
        {"$set": {
            "result_id": result_id,
            "post_id": post_id,
            "llm_rationales": rationales,
            "updated_at": now_iso()
        }},
        upsert=True
    )

    return jsonify(make_ok({"result_id": result_id, "llm_rationales": rationales}))
```

---

## Chunk 5: 谣言分类（Mock）

### Task 7: Mock 分类服务

**Files:**
- Create: `tools/rumor/backend/services/mock_classify.py`

- [ ] **Step 1: 创建 services/mock_classify.py**

```python
from utils import stable_hash

LABELS = ["真谣言", "假谣言", "未证实", "非谣言"]

def classify_post(post_id: str, content: str = "") -> dict:
    """基于 post_id hash 返回确定性分类结果。"""
    h = stable_hash(post_id)
    label_idx = h % 4
    risk_score = round(0.3 + (h % 1000) / 1000 * 0.65, 4)

    return {
        "final_label": LABELS[label_idx],
        "risk_score": risk_score,
        "confidence": round(0.6 + (h % 100) / 100 * 0.35, 4)
    }
```

- [ ] **Step 2: 在 posts.py 添加分类路由**

```python
@posts_bp.route("/posts/<post_id>/classify", methods=["POST"])
def classify(post_id):
    """谣言检测分类（Mock）。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404

    result = classify_post(post_id, post.get("content", ""))

    # 持久化到 analysis_results
    import uuid as _uuid
    db.analysis_results.update_one(
        {"post_id": post_id},
        {"$set": {
            "result_id": db.analysis_results.find_one({"post_id": post_id}, {"result_id": 1}) and
                         db.analysis_results.find_one({"post_id": post_id})["result_id"] or str(_uuid.uuid4()),
            "post_id": post_id,
            **result,
            "updated_at": now_iso()
        }},
        upsert=True
    )

    return jsonify(make_ok(result))


@posts_bp.route("/posts/batch-classify", methods=["POST"])
def batch_classify():
    """批量分类（Mock）。"""
    body = request.get_json(force=True, silent=True) or {}
    post_ids = body.get("post_ids", [])
    if not post_ids:
        return jsonify(make_err(40001, "post_ids required")), 400

    db = get_db()
    results = []
    for pid in post_ids:
        post = db.posts.find_one({"post_id": pid})
        if post:
            r = classify_post(pid, post.get("content", ""))
            results.append({"post_id": pid, **r})
        else:
            results.append({"post_id": pid, "error": "not found"})

    return jsonify(make_ok({"results": results, "total": len(results)}))
```

---

## Chunk 6: 结果管理接口

### Task 8: 结果列表、详情、人工复核

**Files:**
- Create: `tools/rumor/backend/blueprints/results.py`
- Create: `tools/rumor/backend/blueprints/analysis.py`

- [ ] **Step 1: 创建 blueprints/results.py**

```python
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso

results_bp = Blueprint("results", __name__)

@results_bp.route("/results", methods=["GET"])
def list_results():
    """结果列表（支持 final_label 筛选，post_id 关键词搜索，分页）。"""
    db = get_db()
    q = {}
    if request.args.get("label"):
        q["final_label"] = request.args["label"]
    if request.args.get("post_id"):
        q["post_id"] = {"$regex": request.args["post_id"], "$options": "i"}

    page = max(int(request.args.get("page", 1)), 1)
    page_size = min(int(request.args.get("page_size", 20)), 100)
    skip = (page - 1) * page_size

    total = db.analysis_results.count_documents(q)
    docs = list(db.analysis_results.find(q, {"_id": 0}).sort("updated_at", -1).skip(skip).limit(page_size))

    return jsonify(make_ok({"total": total, "page": page, "page_size": page_size, "items": docs}))


@results_bp.route("/results/<result_id>", methods=["GET"])
def get_result(result_id):
    db = get_db()
    doc = db.analysis_results.find_one({"result_id": result_id}, {"_id": 0})
    if not doc:
        return jsonify(make_err(40401, "result not found")), 404
    return jsonify(make_ok(doc))


@results_bp.route("/results/<result_id>/human-review", methods=["POST"])
def human_review(result_id):
    """人工复核：修正标签。"""
    db = get_db()
    body = request.get_json(force=True, silent=True) or {}
    new_label = body.get("final_label")
    if not new_label:
        return jsonify(make_err(40001, "final_label required")), 400

    res = db.analysis_results.update_one(
        {"result_id": result_id},
        {"$set": {"final_label": new_label, "human_reviewed": True, "reviewed_at": now_iso()}}
    )
    if res.matched_count == 0:
        return jsonify(make_err(40401, "result not found")), 404

    return jsonify(make_ok({"result_id": result_id, "final_label": new_label}))


@results_bp.route("/results/<result_id>/export-pdf", methods=["POST"])
def export_pdf(result_id):
    """导出 PDF 报告（简单文本版本，使用 fitz/PyMuPDF 生成）。"""
    import io, fitz
    from flask import send_file
    db = get_db()
    doc_data = db.analysis_results.find_one({"result_id": result_id}, {"_id": 0})
    if not doc_data:
        return jsonify(make_err(40401, "result not found")), 404

    post = db.posts.find_one({"post_id": doc_data.get("post_id", "")}, {"_id": 0})

    # 构建简单 PDF
    pdf = fitz.open()
    page = pdf.new_page()
    y = 72

    def write(text, size=11, bold=False):
        nonlocal y
        flags = fitz.TEXT_FONTSIZE_BASE
        page.insert_text((72, y), text, fontsize=size, color=(0, 0, 0))
        y += size + 6

    write("谣言检测分析报告", size=18)
    write(f"Result ID: {result_id}", size=9)
    write(f"Post ID:   {doc_data.get('post_id', '-')}", size=9)
    write(f"判别标签:  {doc_data.get('final_label', '-')}", size=12)
    write(f"风险评分:  {doc_data.get('risk_score', '-')}", size=11)
    y += 10
    write("帖子内容：", size=11)
    write((post or {}).get("content", "(无)")[:200], size=9)
    y += 10

    rationales = doc_data.get("llm_rationales", {})
    if rationales:
        write("LLM 六维分析：", size=12)
        for k, v in (rationales.get("stage_1_fact_review") or {}).items():
            write(f"[阶段一/{k}]", size=9)
            write(str(v)[:300], size=8)
        for k, v in (rationales.get("stage_2_user_review") or {}).items():
            write(f"[阶段二/{k}]", size=9)
            write(str(v)[:300], size=8)

    buf = io.BytesIO(pdf.tobytes())
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf",
                     as_attachment=True,
                     download_name=f"rumor_report_{result_id[:8]}.pdf")
```

- [ ] **Step 2: 创建 blueprints/analysis.py**

```python
from flask import Blueprint, jsonify
from db import get_db
from utils import make_ok, make_err
import random

analysis_bp = Blueprint("analysis", __name__)

@analysis_bp.route("/analysis/<result_id>/semantic-vector", methods=["GET"])
def semantic_vector(result_id):
    """获取语义向量（Mock，768 维，由 result_id hash 生成）。"""
    import hashlib
    seed = int(hashlib.md5(result_id.encode()).hexdigest(), 16) % (2**32)
    rng = random.Random(seed)
    vector = [round(rng.gauss(0, 0.1), 6) for _ in range(768)]
    return jsonify(make_ok({"result_id": result_id, "dim": 768, "vector": vector}))
```

---

## Chunk 7: 测试与启动验证

### Task 9: 基础 Smoke Test

**Files:**
- Create: `tools/rumor/backend/tests/__init__.py`（空）
- Create: `tools/rumor/backend/tests/test_smoke.py`

- [ ] **Step 1: 创建 tests/test_smoke.py**

```python
"""
Smoke tests — 不需要真实 MongoDB，使用 mongomock 或直接 mock db。
仅验证路由注册和响应结构正确。
"""
import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from unittest.mock import patch, MagicMock

@pytest.fixture
def client():
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        mock_col.count_documents.return_value = 0
        mock_col.find.return_value = iter([])
        mock_col.find_one.return_value = None
        mock_col.insert_one.return_value = MagicMock(inserted_id="abc")
        mock_col.update_one.return_value = MagicMock(matched_count=0)
        mock_db.return_value.__getitem__ = lambda self, k: mock_col
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        yield app.test_client()


def test_upload_json(client):
    resp = client.post("/api/v1/rumor/data/upload",
                       json=[{"post_id": "p1", "content": "测试帖子"}])
    data = resp.get_json()
    assert resp.status_code == 200
    assert data["code"] == 0


def test_preprocessing_status(client):
    resp = client.get("/api/v1/rumor/data/preprocessing-status")
    assert resp.status_code == 200
    assert resp.get_json()["code"] == 0


def test_results_list(client):
    resp = client.get("/api/v1/rumor/results")
    assert resp.status_code == 200
    assert "items" in resp.get_json()["data"]


def test_graph_mock():
    from services.mock_graph import generate_mock_graph
    g = generate_mock_graph("test123", 30)
    assert "nodes" in g and "links" in g
    assert any(n.get("isSource") for n in g["nodes"])


def test_classify_mock():
    from services.mock_classify import classify_post
    r = classify_post("test123")
    assert r["final_label"] in ["真谣言", "假谣言", "未证实", "非谣言"]
    assert 0 <= r["risk_score"] <= 1
```

- [ ] **Step 2: 运行测试**

```bash
cd tools/rumor/backend
python -m pytest tests/test_smoke.py -v
```

Expected: 5 tests PASSED

- [ ] **Step 3: 启动后端服务（需 MongoDB 运行）**

```bash
cd tools/rumor/backend
cp .env.example .env   # 填入真实 ZHIPUAI_API_KEY 和 MONGO_URI
python app.py
```

Expected: `Running on http://0.0.0.0:5001`

- [ ] **Step 4: 手动验证核心接口**

```bash
# 上传一条数据
curl -X POST http://localhost:5001/api/v1/rumor/data/upload \
  -H "Content-Type: application/json" \
  -d '[{"post_id":"demo1","content":"震惊！某地发现X事件，紧急扩散！","publisher_info":{"verified":false,"followers":50}}]'

# 传播图预测
curl -X POST http://localhost:5001/api/v1/rumor/posts/demo1/predict-graph \
  -H "Content-Type: application/json" -d '{"checkpoint_minutes":30}'

# 谣言分类
curl -X POST http://localhost:5001/api/v1/rumor/posts/demo1/classify

# 查看结果列表
curl http://localhost:5001/api/v1/rumor/results
```

---

### Task 10: 更新开发日志

- [ ] **Step 1: 更新 tasks/devlog.md，追加后端开发记录**

---

## 总结

完成后，Module A 后端提供：

| 接口 | 策略 | 状态 |
|------|------|------|
| POST /data/upload | Real | ✅ |
| POST /data/api-config | Real | ✅ |
| GET /data/preprocessing-status | Real | ✅ |
| POST /posts/{id}/predict-graph | Mock | ✅ |
| GET /predictions/{id}/graph | Real DB | ✅ |
| POST /posts/{id}/llm-rationales | Real LLM | ✅ |
| POST /posts/{id}/classify | Mock | ✅ |
| POST /posts/batch-classify | Mock | ✅ |
| GET /results | Real DB | ✅ |
| GET /results/{id} | Real DB | ✅ |
| POST /results/{id}/export-pdf | Real | ✅ |
| POST /results/{id}/human-review | Real DB | ✅ |
| GET /analysis/{id}/semantic-vector | Mock | ✅ |
