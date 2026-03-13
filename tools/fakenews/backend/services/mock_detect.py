from utils import stable_hash

FAKE_REASONS = [
    "情感煽动性词汇比例异常高",
    "缺乏可核实的信息来源",
    "与已知事实存在明显矛盾",
    "使用了夸大或歪曲性描述",
    "传播链路异常，来源不明",
    "语言模式符合谣言特征",
    "图文内容存在明显不一致",
    "发布账号历史信誉度低",
    "内容与官方声明相悖",
    "使用了误导性标题党手法",
]

REAL_REASONS = [
    "引用了可核实的数据来源",
    "与多方权威机构信息一致",
    "信息来源具有较高公信力",
    "内容逻辑严谨，表述客观",
    "图文内容高度一致",
    "发布账号历史信誉度良好",
    "经过多方交叉验证",
    "语言风格专业规范",
    "时间线索清晰完整",
    "细节描述准确可查",
]

UNCERTAIN_FACTORS = [
    "图文一致性待进一步核实",
    "部分信息来源尚未得到证实",
    "相关背景信息不够充分",
    "存在多种解读可能",
    "关键细节有待补充确认",
    "传播路径需要进一步追踪",
    "信息时效性有待验证",
]

TEXT_PATTERNS = ["叙述型", "情感煽动型", "事实陈述型", "观点论述型", "混合型"]
SENTENCE_STRUCTURES = ["简单句为主", "复合句为主", "短句密集", "长句连贯", "结构多样"]
LEXICAL_CHOICES = ["情绪化词汇偏多", "中性客观词汇为主", "专业术语丰富", "口语化表达明显", "措辞审慎"]
CONSISTENCY_LEVELS = ["高度一致", "基本一致", "存在细微矛盾", "部分不一致", "明显矛盾"]
SOURCE_RELIABILITY = ["来源可靠", "来源较为可靠", "来源可信度存疑", "来源不明确", "来源不可靠"]
IMAGE_ANALYSES = ["图文高度匹配", "图文基本吻合", "图文存在差异", "图文关联性弱", "无法判断关联性"]
RISK_WARNINGS = [
    "该内容具有较高的虚假信息风险，建议谨慎传播",
    "检测到多项虚假信息特征，请勿轻信并转发",
    "该内容可能存在误导性，建议核实后再传播",
    "内容中存在明显的造假痕迹，请保持警惕",
    "该信息与已知事实存在较大出入，建议核查",
]


def detect_news(text: str, modal_status: str = "text_only") -> dict:
    """基于确定性hash生成虚假新闻检测结果（Mock）。"""
    h = stable_hash(text[:200] + "|" + modal_status)

    label = ["fake", "real"][h % 2]
    fake_prob = round(0.15 + (h % 700) / 1000, 4)
    real_prob = round(1 - fake_prob, 4)
    confidence = round(0.55 + (h % 450) / 1000, 4)

    text_score = round(0.3 + (h % 600) / 1000, 4)
    shared_score = round(0.3 + ((h >> 4) % 600) / 1000, 4)
    specific_text_score = round(0.3 + ((h >> 8) % 600) / 1000, 4)

    if modal_status == "text_only":
        image_score = None
        specific_image_score = None
        image_analysis = None
    else:
        image_score = round(0.3 + ((h >> 12) % 600) / 1000, 4)
        specific_image_score = round(0.3 + ((h >> 16) % 600) / 1000, 4)
        image_analysis = IMAGE_ANALYSES[(h >> 20) % len(IMAGE_ANALYSES)]

    fake_reasons = [
        FAKE_REASONS[(h + i) % len(FAKE_REASONS)] for i in range(3)
    ]
    real_reasons = [
        REAL_REASONS[(h + i) % len(REAL_REASONS)] for i in range(3)
    ]
    uncertain_factors = [
        UNCERTAIN_FACTORS[(h + i) % len(UNCERTAIN_FACTORS)] for i in range(3)
    ]

    return {
        "label": label,
        "fake_prob": fake_prob,
        "real_prob": real_prob,
        "confidence": confidence,
        "modal_status": modal_status,
        "feature_scores": {
            "text_score": text_score,
            "image_score": image_score,
            "shared_score": shared_score,
            "specific_text_score": specific_text_score,
            "specific_image_score": specific_image_score,
        },
        "reasons": {
            "fake_reasons": fake_reasons,
            "real_reasons": real_reasons,
            "uncertain_factors": uncertain_factors,
        },
        "details": {
            "text_pattern": TEXT_PATTERNS[h % len(TEXT_PATTERNS)],
            "sentence_structure": SENTENCE_STRUCTURES[(h >> 2) % len(SENTENCE_STRUCTURES)],
            "lexical_choice": LEXICAL_CHOICES[(h >> 4) % len(LEXICAL_CHOICES)],
            "information_consistency": CONSISTENCY_LEVELS[(h >> 6) % len(CONSISTENCY_LEVELS)],
            "source_reliability": SOURCE_RELIABILITY[(h >> 8) % len(SOURCE_RELIABILITY)],
            "image_analysis": image_analysis,
        },
        "risk_warning": RISK_WARNINGS[h % len(RISK_WARNINGS)] if label == "fake" else None,
    }
