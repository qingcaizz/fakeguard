import uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso
from config import OPENROUTER_API_KEY

classify_bp = Blueprint("classify", __name__)


@classify_bp.route("/reports/<report_id>/classify/llm", methods=["POST"])
def classify_llm(report_id):
    db = get_db()
    report = db.reports.find_one({"report_id": report_id}, {"_id": 0})
    if not report:
        return jsonify(make_err(40401, "财报不存在")), 404

    body = request.get_json(silent=True) or {}
    model_name = body.get("model_name")

    # 获取原理性说明
    logic_item = db.logic_items.find_one({"report_id": report_id}, {"_id": 0})
    logic_content = logic_item["logic_content"] if logic_item else f"财报基本信息：{report.get('security_name')} {report.get('report_year')}年报"

    from services.llm_fraud import classify_cot
    result = classify_cot(report, logic_content, model_name)

    result_id = str(uuid.uuid4())
    doc = {
        "result_id": result_id,
        "report_id": report_id,
        "method_type": "LLM-CoT",
        "risk_label": result["risk_label"],
        "confidence": result["confidence"],
        "rationale": result.get("rationale", ""),
        "model_name": result.get("model_name", ""),
        "llm_used": result.get("llm_used", False),
        "created_at": now_iso(),
    }
    db.fraud_results.insert_one(doc)

    return jsonify(make_ok({
        "result_id": result_id,
        "method_type": "LLM-CoT",
        "risk_label": result["risk_label"],
        "confidence": result["confidence"],
        "rationale": result.get("rationale", ""),
        "llm_used": result.get("llm_used", False),
    }))


@classify_bp.route("/reports/<report_id>/classify/damf", methods=["POST"])
def classify_damf(report_id):
    db = get_db()
    report = db.reports.find_one({"report_id": report_id}, {"_id": 0})
    if not report:
        return jsonify(make_err(40401, "财报不存在")), 404

    from services.mock_damf import detect_damf
    result = detect_damf(report_id)

    result_id = str(uuid.uuid4())
    doc = {
        "result_id": result_id,
        "report_id": report_id,
        **result,
        "created_at": now_iso(),
    }
    db.fraud_results.insert_one(doc)

    return jsonify(make_ok({
        "result_id": result_id,
        **result,
    }))


@classify_bp.route("/results", methods=["GET"])
def list_results():
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = min(100, max(1, int(request.args.get("page_size", 20))))
    except (ValueError, TypeError):
        page, page_size = 1, 20

    query = {}
    if request.args.get("method_type") in ("LLM-CoT", "DAMF-Hybrid"):
        query["method_type"] = request.args["method_type"]
    if request.args.get("risk_label") in ("Normal", "High Risk"):
        query["risk_label"] = request.args["risk_label"]

    db = get_db()
    total = db.fraud_results.count_documents(query)
    cursor = db.fraud_results.find(query, {"_id": 0})
    try:
        cursor = cursor.sort("created_at", -1).skip((page - 1) * page_size).limit(page_size)
    except Exception:
        pass
    items = list(cursor)
    return jsonify(make_ok({"items": items, "total": total, "page": page, "page_size": page_size}))


@classify_bp.route("/results/<result_id>", methods=["GET"])
def get_result(result_id):
    db = get_db()
    result = db.fraud_results.find_one({"result_id": result_id}, {"_id": 0})
    if not result:
        return jsonify(make_err(40401, "结果不存在")), 404
    return jsonify(make_ok(result))
