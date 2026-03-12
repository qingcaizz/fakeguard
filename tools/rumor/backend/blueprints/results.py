import io
import re
from flask import Blueprint, request, jsonify, send_file
from db import get_db
from utils import make_ok, make_err, now_iso

try:
    import fitz
    _fitz_available = True
except ImportError:
    _fitz_available = False

results_bp = Blueprint("results", __name__)


@results_bp.route("/results", methods=["GET"])
def list_results():
    db = get_db()
    q = {}
    if request.args.get("label"):
        q["final_label"] = request.args["label"]
    if request.args.get("post_id"):
        q["post_id"] = {"$regex": re.escape(request.args["post_id"]), "$options": "i"}

    try:
        page = max(int(request.args.get("page", 1)), 1)
        page_size = min(int(request.args.get("page_size", 20)), 100)
    except (ValueError, TypeError):
        return jsonify(make_err(40001, "invalid page params")), 400
    skip = (page - 1) * page_size

    total = db.analysis_results.count_documents(q)
    docs = list(db.analysis_results.find(q, {"_id": 0}).sort("updated_at", -1).skip(skip).limit(page_size))

    return jsonify(make_ok({"total": total, "page": page, "page_size": page_size, "items": docs}))


@results_bp.route("/results/<result_id>", methods=["GET"])
def get_result(result_id):
    db = get_db()
    doc = db.analysis_results.find_one({"result_id": result_id}, {"_id": 0})
    if not doc:
        return jsonify(make_err(40401, "result not found")), 404
    return jsonify(make_ok(doc))


@results_bp.route("/results/<result_id>/human-review", methods=["POST"])
def human_review(result_id):
    db = get_db()
    body = request.get_json(force=True, silent=True) or {}
    new_label = body.get("final_label")
    if not new_label:
        return jsonify(make_err(40001, "final_label required")), 400

    res = db.analysis_results.update_one(
        {"result_id": result_id},
        {"$set": {"final_label": new_label, "human_reviewed": True, "reviewed_at": now_iso()}}
    )
    if res.matched_count == 0:
        return jsonify(make_err(40401, "result not found")), 404

    return jsonify(make_ok({"result_id": result_id, "final_label": new_label}))


@results_bp.route("/results/<result_id>/export-pdf", methods=["POST"])
def export_pdf(result_id):
    if not _fitz_available:
        return jsonify(make_err(50001, "PDF export unavailable: PyMuPDF not installed")), 500
    db = get_db()
    doc_data = db.analysis_results.find_one({"result_id": result_id}, {"_id": 0})
    if not doc_data:
        return jsonify(make_err(40401, "result not found")), 404

    post = db.posts.find_one({"post_id": doc_data.get("post_id", "")}, {"_id": 0})

    pdf = fitz.open()
    page = pdf.new_page()
    y = 72

    def write(text, size=11):
        nonlocal y
        page.insert_text((72, y), text, fontsize=size, color=(0, 0, 0))
        y += size + 8

    write("谣言检测分析报告", size=18)
    write(f"Result ID: {result_id}", size=9)
    write(f"Post ID:   {doc_data.get('post_id', '-')}", size=9)
    write(f"判别标签:  {doc_data.get('final_label', '-')}", size=12)
    write(f"风险评分:  {doc_data.get('risk_score', '-')}", size=11)
    y += 8
    write("帖子内容：", size=11)
    content = (post or {}).get("content", "(无)")[:200]
    write(content, size=9)
    y += 8

    rationales = doc_data.get("llm_rationales", {})
    if rationales:
        write("LLM 六维分析：", size=12)
        for k, v in (rationales.get("stage_1_fact_review") or {}).items():
            write(f"[阶段一/{k}]", size=9)
            write(str(v)[:300], size=8)
        for k, v in (rationales.get("stage_2_user_review") or {}).items():
            write(f"[阶段二/{k}]", size=9)
            write(str(v)[:300], size=8)

    buf = io.BytesIO(pdf.tobytes())
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf",
                     as_attachment=True,
                     download_name=f"rumor_report_{result_id[:8]}.pdf")
