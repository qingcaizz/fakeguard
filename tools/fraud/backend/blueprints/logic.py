import uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso
from config import OPENROUTER_API_KEY

logic_bp = Blueprint("logic", __name__)


@logic_bp.route("/reports/<report_id>/generate-logic", methods=["POST"])
def generate_logic(report_id):
    db = get_db()
    report = db.reports.find_one({"report_id": report_id}, {"_id": 0})
    if not report:
        return jsonify(make_err(40401, "财报不存在")), 404

    body = request.get_json(silent=True) or {}
    chapter_types = body.get("chapter_types", ["MD&A", "审计意见", "重要事项"])
    model_name = body.get("model_name")

    # 获取章节内容
    chapters = list(db.chapters.find({"report_id": report_id, "chapter_type": {"$in": chapter_types}}, {"_id": 0}))
    chapter_content = "\n\n".join([f"【{c['chapter_type']}】\n{c['content']}" for c in chapters])
    if not chapter_content:
        chapter_content = f"该公司{report.get('report_year')}年度财务报告（章节内容待提取）"

    from services.llm_fraud import generate_logic as _gen_logic
    result = _gen_logic(report, chapter_content, model_name)

    logic_id = str(uuid.uuid4())
    db.logic_items.update_one(
        {"report_id": report_id},
        {"$set": {
            "logic_id": logic_id,
            "report_id": report_id,
            "logic_content": result["logic_content"],
            "model_name": result["model_name"],
            "prompt_version": result.get("prompt_version", "v1"),
            "llm_used": result.get("llm_used", False),
            "generate_time": now_iso(),
        }},
        upsert=True
    )

    return jsonify(make_ok({
        "logic_id": logic_id,
        "logic_content": result["logic_content"],
        "model_name": result["model_name"],
        "llm_used": result.get("llm_used", False),
    }))
