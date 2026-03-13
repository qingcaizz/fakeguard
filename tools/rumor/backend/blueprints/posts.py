import uuid
from flask import Blueprint, request, jsonify
from db import get_db
from utils import make_ok, make_err, now_iso
from services.mock_graph import generate_mock_graph
from services.mock_classify import classify_post
from services.llm_rationales import generate_llm_rationales

posts_bp = Blueprint("posts", __name__)


@posts_bp.route("/posts/<post_id>", methods=["GET"])
def get_post(post_id):
    """获取单条帖子信息。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id}, {"_id": 0})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404
    return jsonify(make_ok(post))


@posts_bp.route("/posts/<post_id>/predict-graph", methods=["POST"])
def predict_graph(post_id):
    """传播结构预测（Mock）。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404

    body = request.get_json(force=True, silent=True) or {}
    checkpoint = int(body.get("checkpoint_minutes", 30))

    graph_data = generate_mock_graph(post_id, checkpoint)

    pred_id = str(uuid.uuid4())
    pred_doc = {
        "pred_id": pred_id,
        "post_id": post_id,
        "check_point": f"发布后{checkpoint}分钟",
        "predicted_graph": graph_data,
        "node_count": graph_data["meta"]["node_count"],
        "avg_confidence": graph_data["meta"]["avg_confidence"],
        "created_at": now_iso()
    }
    db.predictions.insert_one(pred_doc)

    return jsonify(make_ok({"pred_id": pred_id, **graph_data["meta"]}))


@posts_bp.route("/predictions/<pred_id>/graph", methods=["GET"])
def get_graph(pred_id):
    """获取预测图（D3.js 格式）。"""
    db = get_db()
    pred = db.predictions.find_one({"pred_id": pred_id}, {"_id": 0})
    if not pred:
        return jsonify(make_err(40401, "prediction not found")), 404
    return jsonify(make_ok(pred["predicted_graph"]))


@posts_bp.route("/posts/<post_id>/llm-rationales", methods=["POST"])
def llm_rationales(post_id):
    """LLM 六维理由生成（Real，调用 GLM-4.5）。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404

    try:
        rationales = generate_llm_rationales(
            content=post.get("content", ""),
            publisher_info=post.get("publisher_info", {})
        )
    except Exception as e:
        return jsonify(make_err(50011, f"LLM call failed: {str(e)}")), 500

    result_id = str(uuid.uuid4())
    existing = db.analysis_results.find_one({"post_id": post_id}, {"result_id": 1})
    if existing:
        result_id = existing.get("result_id", result_id)

    db.analysis_results.update_one(
        {"post_id": post_id},
        {"$set": {
            "result_id": result_id,
            "post_id": post_id,
            "content_preview": post.get("content", "")[:50],
            "llm_rationales": rationales,
            "updated_at": now_iso()
        }},
        upsert=True
    )

    return jsonify(make_ok({"result_id": result_id, "llm_rationales": rationales}))


@posts_bp.route("/posts/<post_id>/classify", methods=["POST"])
def classify(post_id):
    """谣言检测分类（Mock）。"""
    db = get_db()
    post = db.posts.find_one({"post_id": post_id})
    if not post:
        return jsonify(make_err(40401, f"post {post_id} not found")), 404

    result = classify_post(post_id, post.get("content", ""))

    existing = db.analysis_results.find_one({"post_id": post_id}, {"result_id": 1})
    result_id = existing.get("result_id") if existing else str(uuid.uuid4())

    db.analysis_results.update_one(
        {"post_id": post_id},
        {"$set": {
            "result_id": result_id,
            "post_id": post_id,
            "content_preview": post.get("content", "")[:50],
            **result,
            "updated_at": now_iso()
        }},
        upsert=True
    )

    return jsonify(make_ok(result))


@posts_bp.route("/posts/batch-classify", methods=["POST"])
def batch_classify():
    """批量分类（Mock）。"""
    body = request.get_json(force=True, silent=True) or {}
    post_ids = body.get("post_ids", [])
    if not post_ids:
        return jsonify(make_err(40001, "post_ids required")), 400

    if len(post_ids) > 100:
        return jsonify(make_err(40001, "batch size exceeds limit of 100")), 400

    db = get_db()
    post_map = {p["post_id"]: p for p in db.posts.find({"post_id": {"$in": post_ids}}, {"_id": 0})}

    results = []
    for pid in post_ids:
        post = post_map.get(pid)
        if post:
            r = classify_post(pid, post.get("content", ""))
            results.append({"post_id": pid, **r})
        else:
            results.append({"post_id": pid, "error": "not found"})

    return jsonify(make_ok({"results": results, "total": len(results)}))
