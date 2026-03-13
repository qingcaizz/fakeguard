from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify
from db import get_db
from utils import make_ok

stats_bp = Blueprint("stats", __name__)


@stats_bp.route("/stats/industry-distribution", methods=["GET"])
def industry_distribution():
    db = get_db()
    pipeline = [
        {"$group": {"_id": "$industry_type", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}}
    ]
    result = list(db.reports.aggregate(pipeline))
    data = [{"name": r["_id"] or "未知", "value": r["count"]} for r in result]
    return jsonify(make_ok(data))


@stats_bp.route("/stats/risk-overview", methods=["GET"])
def risk_overview():
    db = get_db()

    total = db.fraud_results.count_documents({})
    high_risk = db.fraud_results.count_documents({"risk_label": "High Risk"})
    normal = db.fraud_results.count_documents({"risk_label": "Normal"})
    high_risk_rate = round(high_risk / total, 4) if total > 0 else 0.0

    # 近7天趋势
    today = datetime.now(timezone.utc).date()
    dates = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]

    pipeline = [
        {"$match": {"created_at": {"$gte": (today - timedelta(days=6)).isoformat()}}},
        {"$group": {
            "_id": {"$substr": ["$created_at", 0, 10]},
            "count": {"$sum": 1}
        }}
    ]
    trend_raw = {r["_id"]: r["count"] for r in db.fraud_results.aggregate(pipeline)}
    daily_trend = [{"date": d, "count": trend_raw.get(d, 0)} for d in dates]

    return jsonify(make_ok({
        "total": total,
        "high_risk_count": high_risk,
        "normal_count": normal,
        "high_risk_rate": high_risk_rate,
        "daily_trend": daily_trend,
    }))
