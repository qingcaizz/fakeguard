from utils import stable_hash

LABELS = ["真谣言", "假谣言", "未证实", "非谣言"]

def classify_post(post_id: str, content: str = "") -> dict:
    """基于 post_id hash 返回确定性分类结果。"""
    h = stable_hash(post_id)
    label_idx = h % 4
    risk_score = round(0.3 + (h % 1000) / 1000 * 0.65, 4)

    return {
        "final_label": LABELS[label_idx],
        "risk_score": risk_score,
        "confidence": round(0.6 + (h % 100) / 100 * 0.35, 4)
    }
