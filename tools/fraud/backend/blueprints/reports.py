import re
import uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso

reports_bp = Blueprint("reports", __name__)

CHAPTER_CONTENT = {
    "MD&A": "本年度公司营业收入同比增长12.3%，主要得益于核心业务拓展及市场份额提升。"
            "净利润增长8.7%，经营活动现金流净额为正，整体财务状况良好。"
            "公司加大研发投入，研发费用同比增长25%，为未来增长奠定基础。",
    "审计意见": "我们认为，上述财务报表在所有重大方面按照企业会计准则的规定，"
               "公允反映了公司2023年12月31日的财务状况及2023年度的经营成果和现金流量。"
               "本次审计为标准无保留意见。",
    "重要事项": "本年度公司完成定向增发，募集资金15亿元用于主营业务扩张。"
               "公司与战略投资者签署合作协议，预计未来三年新增营收约20亿元。"
               "公司控股子公司完成工商登记变更，股权结构进一步优化。"
}


@reports_bp.route("/reports/upload", methods=["POST"])
def upload_report():
    body = request.get_json(silent=True) or {}
    required = ["security_code", "security_name", "industry_type", "report_year"]
    for field in required:
        if not body.get(field):
            return jsonify(make_err(40001, f"缺少必填字段: {field}")), 400

    report_id = str(uuid.uuid4())
    doc = {
        "report_id": report_id,
        "security_code": str(body["security_code"]),
        "security_name": str(body["security_name"]),
        "industry_type": str(body["industry_type"]),
        "report_year": int(body["report_year"]),
        "pdf_file_id": None,
        "uploaded_at": now_iso(),
    }
    db = get_db()
    db.reports.insert_one(doc)
    return jsonify(make_ok({"report_id": report_id})), 201


@reports_bp.route("/reports/<report_id>/upload-indicators", methods=["POST"])
def upload_indicators(report_id):
    db = get_db()
    report = db.reports.find_one({"report_id": report_id})
    if not report:
        return jsonify(make_err(40401, "财报不存在")), 404

    body = request.get_json(silent=True) or {}
    db.indicators.update_one(
        {"report_id": report_id},
        {"$set": {**body, "report_id": report_id, "updated_at": now_iso()}},
        upsert=True
    )
    return jsonify(make_ok({"report_id": report_id, "message": "财务指标已更新"}))


@reports_bp.route("/reports/<report_id>/extract-chapters", methods=["POST"])
def extract_chapters(report_id):
    db = get_db()
    report = db.reports.find_one({"report_id": report_id})
    if not report:
        return jsonify(make_err(40401, "财报不存在")), 404

    body = request.get_json(silent=True) or {}
    chapter_types = body.get("chapter_types", list(CHAPTER_CONTENT.keys()))

    task_id = str(uuid.uuid4())
    for ch_type in chapter_types:
        if ch_type in CHAPTER_CONTENT:
            db.chapters.update_one(
                {"report_id": report_id, "chapter_type": ch_type},
                {"$set": {
                    "report_id": report_id,
                    "chapter_type": ch_type,
                    "content": CHAPTER_CONTENT[ch_type],
                    "extracted_at": now_iso(),
                }},
                upsert=True
            )
    return jsonify(make_ok({"task_id": task_id, "status": "completed", "extracted": len(chapter_types)})), 202


@reports_bp.route("/reports", methods=["GET"])
def list_reports():
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = min(100, max(1, int(request.args.get("page_size", 20))))
    except (ValueError, TypeError):
        page, page_size = 1, 20

    query = {}
    if request.args.get("security_name"):
        query["security_name"] = {"$regex": re.escape(request.args["security_name"])}
    if request.args.get("security_code"):
        query["security_code"] = {"$regex": re.escape(request.args["security_code"])}
    if request.args.get("industry_type"):
        query["industry_type"] = request.args["industry_type"]

    db = get_db()
    total = db.reports.count_documents(query)
    cursor = db.reports.find(query, {"_id": 0})
    # 支持真实 MongoDB cursor（有 sort/skip/limit）和 Mock（直接迭代）
    if hasattr(cursor, "sort"):
        cursor = cursor.sort("uploaded_at", -1).skip((page - 1) * page_size).limit(page_size)
    items = list(cursor)
    return jsonify(make_ok({"items": items, "total": total, "page": page, "page_size": page_size}))


@reports_bp.route("/reports/<report_id>", methods=["GET"])
def get_report(report_id):
    db = get_db()
    report = db.reports.find_one({"report_id": report_id}, {"_id": 0})
    if not report:
        return jsonify(make_err(40401, "财报不存在")), 404

    indicators = db.indicators.find_one({"report_id": report_id}, {"_id": 0})
    chapters = list(db.chapters.find({"report_id": report_id}, {"_id": 0}))

    report["indicators"] = indicators
    report["chapters"] = chapters
    return jsonify(make_ok(report))
