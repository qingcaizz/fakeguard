from flask import Blueprint, jsonify
from db import get_db
from utils import make_ok, make_err

results_bp = Blueprint("results", __name__)

RESULT_FIELDS = {"_id": 0, "task_id": 1, "result_id": 1, "task_type": 1,
                 "label": 1, "fake_prob": 1, "real_prob": 1, "confidence": 1,
                 "modal_status": 1, "feature_scores": 1, "reasons": 1,
                 "details": 1, "risk_warning": 1, "created_at": 1}


@results_bp.route("/results/<task_id>", methods=["GET"])
def get_result(task_id):
    db = get_db()
    task = db.news_items.find_one({"task_id": task_id}, {"task_type": 1, "_id": 0})
    if not task:
        return jsonify(make_err(40401, f"task {task_id} not found")), 404

    if task.get("task_type") == "batch":
        docs = list(db.news_items.find({"task_id": task_id, "deleted": {"$ne": True}}, RESULT_FIELDS))
        return jsonify(make_ok(docs))
    else:
        doc = db.news_items.find_one({"task_id": task_id}, RESULT_FIELDS)
        return jsonify(make_ok(doc))


@results_bp.route("/history/<result_id>", methods=["DELETE"])
def delete_history(result_id):
    db = get_db()
    res = db.news_items.update_one(
        {"result_id": result_id},
        {"$set": {"deleted": True}}
    )
    if res.matched_count == 0:
        return jsonify(make_err(40401, f"result {result_id} not found")), 404
    return jsonify(make_ok({"deleted": True}))
