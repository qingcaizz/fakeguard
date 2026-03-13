from flask import Blueprint, jsonify, current_app
from utils import make_ok, make_err

tasks_bp = Blueprint("tasks", __name__)


@tasks_bp.route("/tasks/<task_id>", methods=["GET"])
def get_task(task_id):
    database = current_app.extensions["db"]
    doc = database.news_items.find_one({"task_id": task_id}, {"_id": 0})
    if not doc:
        return jsonify(make_err(40401, f"task {task_id} not found")), 404
    return jsonify(make_ok({
        "task_id": doc["task_id"],
        "task_type": doc.get("task_type", "single"),
        "status": doc.get("status", "completed"),
        "created_at": doc.get("created_at", ""),
    }))
