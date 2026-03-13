import uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso
from services.mock_detect import detect_news

detect_bp = Blueprint("detect", __name__)


@detect_bp.route("/detect", methods=["POST"])
def single_detect():
    body = request.get_json(force=True, silent=True) or {}
    text = body.get("text", "").strip()
    if not text:
        return jsonify(make_err(40001, "text is required")), 400

    image = body.get("image")
    modal_status = "multimodal" if image else "text_only"

    if modal_status == "multimodal":
        from services.llm_multimodal import detect_multimodal_llm
        result = detect_multimodal_llm(text, image)
    else:
        result = detect_news(text, modal_status)

    task_id = str(uuid.uuid4())
    result_id = str(uuid.uuid4())

    doc = {
        "task_id": task_id,
        "result_id": result_id,
        "task_type": "single",
        "status": "completed",
        "text": text,
        "modal_status": modal_status,
        "deleted": False,
        "created_at": now_iso(),
        **result,
    }

    db = get_db()
    db.news_items.insert_one(doc)

    return jsonify(make_ok({"task_id": task_id, "result_id": result_id, **result}))


@detect_bp.route("/detect/batch", methods=["POST"])
def batch_detect():
    body = request.get_json(force=True, silent=True) or {}
    items = body.get("items", [])

    if not items:
        return jsonify(make_err(40001, "items is required")), 400
    if len(items) > 50:
        return jsonify(make_err(40001, "batch size exceeds limit of 50")), 400

    # 预校验：所有条目必须有text
    for i, item in enumerate(items):
        if not item.get("text", "").strip():
            return jsonify(make_err(40001, f"items[{i}].text is required")), 400

    task_id = str(uuid.uuid4())
    docs = []
    results = []

    for item in items:
        text = item["text"].strip()
        image = item.get("image")
        modal_status = "multimodal" if image else "text_only"
        result = detect_news(text, modal_status)
        result_id = str(uuid.uuid4())

        doc = {
            "task_id": task_id,
            "result_id": result_id,
            "task_type": "batch",
            "status": "completed",
            "text": text,
            "modal_status": modal_status,
            "deleted": False,
            "created_at": now_iso(),
            **result,
        }
        docs.append(doc)
        results.append({"result_id": result_id, **result})

    db = get_db()
    db.news_items.insert_many(docs)

    return jsonify(make_ok({"task_id": task_id, "results": results, "total": len(results)}))
