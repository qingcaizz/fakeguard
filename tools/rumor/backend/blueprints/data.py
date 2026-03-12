import csv, io, json, uuid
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
        records = body if isinstance(body, list) else [body]
    elif "multipart/form-data" in content_type:
        file = request.files.get("file")
        if not file:
            return jsonify(make_err(40001, "no file provided")), 400
        raw = file.read().decode("utf-8")
        filename = (file.filename or "").lower()
        try:
            if filename.endswith(".csv"):
                reader = csv.DictReader(io.StringIO(raw))
                records = [dict(row) for row in reader]
            else:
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
