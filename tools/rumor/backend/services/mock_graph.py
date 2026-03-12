import random
from utils import stable_hash

def generate_mock_graph(post_id: str, checkpoint_minutes: int = 30) -> dict:
    """基于 post_id hash 生成确定性传播图，与 D3.js 前端格式兼容。"""
    rng = random.Random(stable_hash(post_id) ^ checkpoint_minutes)

    observed_count = min(6 + checkpoint_minutes // 15, 12)
    predicted_count = min(8 + checkpoint_minutes // 10, 20)

    nodes = [{
        "id": "source",
        "is_observed": True,
        "isSource": True,
        "influence": 1.0,
        "verified": False,
        "followers": rng.randint(800, 2000),
        "depth": 0
    }]

    for i in range(observed_count):
        nodes.append({
            "id": f"u{i+1}",
            "is_observed": True,
            "influence": round(rng.uniform(0.2, 0.8), 3),
            "verified": rng.random() > 0.8,
            "followers": rng.randint(50, 5000),
            "depth": rng.randint(1, 3)
        })

    for i in range(predicted_count):
        nodes.append({
            "id": f"p{i+1}",
            "is_observed": False,
            "influence": round(rng.uniform(0.1, 0.5), 3),
            "verified": False,
            "followers": rng.randint(20, 800),
            "depth": rng.randint(2, 4)
        })

    links = []
    observed = [n for n in nodes if n["is_observed"] and not n.get("isSource")]
    predicted = [n for n in nodes if not n["is_observed"]]

    for idx, n in enumerate(observed):
        prev_ids = [x["id"] for x in observed[:idx]]
        src = rng.choice(prev_ids) if prev_ids and rng.random() > 0.5 else "source"
        links.append({"source": src, "target": n["id"], "confidence": round(rng.uniform(0.6, 0.95), 3), "is_predicted": False})

    for n in predicted:
        all_prev = [x["id"] for x in nodes if x["id"] != n["id"] and not x["id"].startswith("p")]
        src = rng.choice(all_prev) if all_prev else "source"
        links.append({"source": src, "target": n["id"], "confidence": round(rng.uniform(0.3, 0.7), 3), "is_predicted": True})

    avg_conf = round(sum(l["confidence"] for l in links) / len(links), 3) if links else 0.0
    max_depth = max(n["depth"] for n in nodes)

    return {
        "nodes": nodes,
        "links": links,
        "meta": {
            "node_count": len(nodes),
            "avg_confidence": avg_conf,
            "max_depth": max_depth,
            "checkpoint_minutes": checkpoint_minutes
        }
    }
