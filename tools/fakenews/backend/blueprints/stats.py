from flask import Blueprint, jsonify
from db import get_db
from utils import make_ok
from datetime import datetime, timezone, timedelta

stats_bp = Blueprint("stats", __name__)


@stats_bp.route("/stats", methods=["GET"])
def get_stats():
    db = get_db()
    col = db.news_items

    base_query = {"deleted": {"$ne": True}}

    total = col.count_documents(base_query)
    fake_count = col.count_documents({**base_query, "label": "fake"})
    real_count = col.count_documents({**base_query, "label": "real"})
    text_only_count = col.count_documents({**base_query, "modal_status": "text_only"})
    multimodal_count = col.count_documents({**base_query, "modal_status": "multimodal"})

    # 近7天趋势
    today = datetime.now(timezone.utc)
    seven_days_ago = (today - timedelta(days=6)).strftime("%Y-%m-%d")

    pipeline = [
        {"$match": {**base_query, "created_at": {"$gte": seven_days_ago}}},
        {"$group": {
            "_id": {
                "date": {"$substr": ["$created_at", 0, 10]},
                "label": "$label"
            },
            "count": {"$sum": 1}
        }},
        {"$sort": {"_id.date": 1}}
    ]
    agg_results = list(col.aggregate(pipeline))

    # 整理为按日期分组的结构，确保7天每天都有记录
    date_map = {}
    for i in range(7):
        d = (today - timedelta(days=6 - i)).strftime("%Y-%m-%d")
        date_map[d] = {"date": d, "fake_count": 0, "real_count": 0}

    for item in agg_results:
        date = item["_id"]["date"]
        label = item["_id"]["label"]
        count = item["count"]
        if date in date_map:
            if label == "fake":
                date_map[date]["fake_count"] = count
            elif label == "real":
                date_map[date]["real_count"] = count

    daily_trend = list(date_map.values())

    return jsonify(make_ok({
        "total": total,
        "fake_count": fake_count,
        "real_count": real_count,
        "modal_distribution": {
            "text_only": text_only_count,
            "multimodal": multimodal_count,
        },
        "daily_trend": daily_trend,
    }))
