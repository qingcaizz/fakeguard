from utils import stable_hash

RATIONALE_POOL = [
    "财务指标显示企业整体经营稳健，盈利能力与现金流协调，未发现显著舞弊特征",
    "发展能力指标增速平稳，无异常波动，存货周转率正常，符合行业基准",
    "营运能力指标处于行业合理区间，应收账款周转率无异常，流动资产管理良好",
    "偿债能力指标显示短期流动性充足，资产负债结构合理，无显著财务风险",
    "股权结构较为分散，治理结构完善，独立董事比例符合监管要求",
    "盈利能力指标存在一定波动，建议关注营业净利率持续下降趋势",
    "存货增速（18.7%）显著高于营收增速（6.3%），存在存货积压或虚增风险",
    "应收账款余额增速（24.5%）远高于营收增速（8.2%），潜在坏账风险较高",
    "财务杠杆水平较高（权益乘数3.8），流动比率偏低（0.87），短期偿债压力显著",
    "管理层持股比例异常集中（单一股东超65%），股权制衡度不足，公司治理存在重大风险",
]

GROUPS = ["发展能力", "盈利能力", "营运能力", "偿债能力", "风险水平", "股权结构", "治理结构"]


def detect_damf(report_id: str) -> dict:
    """确定性hash DAMF Mock判别"""
    h = stable_hash(report_id + "|DAMF")

    risk_label = "High Risk" if h % 3 == 0 else "Normal"
    confidence = round(0.60 + (h % 380) / 1000, 4)
    if confidence > 0.99:
        confidence = 0.99
    rationale = RATIONALE_POOL[h % len(RATIONALE_POOL)]

    indicator_scores = {}
    for i, group in enumerate(GROUPS):
        sub_h = stable_hash(report_id + f"|{group}")
        score = round(0.3 + (sub_h % 700) / 1000, 4)
        if score > 1.0:
            score = 1.0
        indicator_scores[group] = score

    return {
        "risk_label": risk_label,
        "confidence": confidence,
        "rationale": rationale,
        "indicator_scores": indicator_scores,
        "method_type": "DAMF-Hybrid",
        "llm_used": False,
        "model_name": "DAMF-Mock",
    }
