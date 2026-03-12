import random
from flask import Blueprint, jsonify
from db import get_db
from utils import make_ok, make_err

analysis_bp = Blueprint("analysis", __name__)

@analysis_bp.route("/analysis/<result_id>/semantic-vector", methods=["GET"])
def semantic_vector(result_id):
    """获取语义向量（Mock，768 维）。"""
    db = get_db()
    if not db.analysis_results.find_one({"result_id": result_id}):
        return jsonify(make_err(40401, "result_id not found")), 404
    import hashlib
    seed = int(hashlib.md5(result_id.encode()).hexdigest(), 16) % (2**32)
    rng = random.Random(seed)
    vector = [round(rng.gauss(0, 0.1), 6) for _ in range(768)]
    return jsonify(make_ok({"result_id": result_id, "dim": 768, "vector": vector}))
