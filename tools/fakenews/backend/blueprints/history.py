from flask import Blueprint, request, jsonify, current_app
from utils import make_ok, make_err

history_bp = Blueprint("history", __name__)


@history_bp.route("/history", methods=["GET"])
def get_history():
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(100, max(1, int(request.args.get("page_size", 20))))
    label = request.args.get("label")
    start_time = request.args.get("start_time")
    end_time = request.args.get("end_time")

    query = {"deleted": {"$ne": True}}
    if label in ("fake", "real"):
        query["label"] = label
    if start_time or end_time:
        query["created_at"] = {}
        if start_time:
            query["created_at"]["$gte"] = start_time
        if end_time:
            query["created_at"]["$lte"] = end_time

    database = current_app.extensions["db"]
    total = database.news_items.count_documents(query)
    items = list(
        database.news_items.find(query, {"_id": 0})
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )

    return jsonify(make_ok({
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }))
