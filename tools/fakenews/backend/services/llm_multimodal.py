import json
import requests
from config import OPENROUTER_API_KEY, OPENROUTER_VISION_MODEL
from utils import stable_hash, now_iso

SYSTEM_PROMPT = """你是一个专业的虚假新闻检测AI。请对提供的新闻文本（以及图片，如果有的话）进行真实性分析，输出严格的JSON格式结果。

输出格式（必须是合法JSON，无其他内容）：
{
  "label": "fake" 或 "real",
  "fake_prob": 0~1的小数（虚假概率）,
  "real_prob": 0~1的小数（真实概率，=1-fake_prob）,
  "confidence": 0.55~0.99的小数（置信度）,
  "feature_scores": {
    "text_score": 0~1（文本可信度）,
    "image_score": 0~1 或 null（图片分析分，无图片时为null）,
    "shared_score": 0~1（多模态共享特征分）,
    "specific_text_score": 0~1（文本特定特征分）,
    "specific_image_score": 0~1 或 null（图片特定特征分，无图片时为null）
  },
  "reasons": {
    "fake_reasons": ["理由1", "理由2", "理由3"],
    "real_reasons": ["理由1", "理由2", "理由3"],
    "uncertain_factors": ["因素1", "因素2", "因素3"]
  },
  "details": {
    "text_pattern": "文本模式描述",
    "sentence_structure": "句式结构描述",
    "lexical_choice": "词汇选择描述",
    "information_consistency": "信息一致性描述",
    "source_reliability": "来源可靠性描述",
    "image_analysis": "图片分析描述或null"
  },
  "risk_warning": "风险警告文本（label=fake时必须提供，label=real时为null）"
}

注意：fake_prob + real_prob 必须等于 1.0"""


def _build_messages(text: str, image: dict | None) -> list:
    """构建发送给视觉模型的消息列表。"""
    content = []

    if image:
        # 支持URL和base64两种方式
        if image.get("url"):
            content.append({
                "type": "image_url",
                "image_url": {"url": image["url"]}
            })
        elif image.get("base64"):
            data = image["base64"]
            # 支持带mime前缀或裸base64
            if not data.startswith("data:"):
                data = f"data:image/jpeg;base64,{data}"
            content.append({
                "type": "image_url",
                "image_url": {"url": data}
            })

    content.append({
        "type": "text",
        "text": f"请分析以下新闻文本的真实性：\n\n{text}\n\n请严格按照JSON格式输出分析结果，不要有任何额外文字。"
    })

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": content}
    ]


def detect_multimodal_llm(text: str, image: dict | None = None) -> dict:
    """
    调用OpenRouter视觉模型进行多模态新闻检测。
    失败时回退到确定性mock结果。
    """
    if not OPENROUTER_API_KEY:
        return _fallback_mock(text, "multimodal" if image else "text_only")

    modal_status = "multimodal" if image else "text_only"

    try:
        messages = _build_messages(text, image)
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:5002",
                "X-Title": "FakeNews Detector"
            },
            json={
                "model": OPENROUTER_VISION_MODEL,
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 1024,
            },
            timeout=60
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()

        # 提取JSON（模型可能在JSON前后加文字）
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError(f"LLM未返回JSON: {raw[:200]}")
        result = json.loads(raw[start:end])

        # 规范化字段
        label = result.get("label", "real")
        fake_prob = round(float(result.get("fake_prob", 0.3)), 4)
        real_prob = round(1 - fake_prob, 4)
        confidence = min(0.99, max(0.55, round(float(result.get("confidence", 0.75)), 4)))

        feature_scores = result.get("feature_scores", {})
        if modal_status == "text_only":
            feature_scores["image_score"] = None
            feature_scores["specific_image_score"] = None

        return {
            "label": label,
            "fake_prob": fake_prob,
            "real_prob": real_prob,
            "confidence": confidence,
            "modal_status": modal_status,
            "llm_used": True,
            "llm_model": OPENROUTER_VISION_MODEL,
            "feature_scores": {
                "text_score": round(float(feature_scores.get("text_score", 0.5)), 4),
                "image_score": feature_scores.get("image_score"),
                "shared_score": round(float(feature_scores.get("shared_score", 0.5)), 4),
                "specific_text_score": round(float(feature_scores.get("specific_text_score", 0.5)), 4),
                "specific_image_score": feature_scores.get("specific_image_score"),
            },
            "reasons": result.get("reasons", _default_reasons()),
            "details": result.get("details", _default_details(modal_status)),
            "risk_warning": result.get("risk_warning") if label == "fake" else None,
        }

    except Exception as e:
        # 失败时回退mock，记录错误原因
        import traceback
        traceback.print_exc()
        err_msg = str(e)
        if "429" in err_msg:
            reason = "LLM_RATE_LIMITED"
        elif "timeout" in err_msg.lower():
            reason = "LLM_TIMEOUT"
        else:
            reason = "LLM_ERROR"
        print(f"[LLM multimodal] 调用失败({reason})，回退mock: {e}")
        result = _fallback_mock(text, modal_status)
        result["llm_used"] = False
        result["llm_fallback_reason"] = reason
        return result


def _fallback_mock(text: str, modal_status: str) -> dict:
    """LLM调用失败时的确定性mock回退。"""
    from services.mock_detect import detect_news
    return detect_news(text, modal_status)


def _default_reasons() -> dict:
    return {
        "fake_reasons": ["文本情感倾向异常", "缺乏可验证来源", "信息内容夸大"],
        "real_reasons": ["表述客观中立", "信息来源可查", "逻辑结构合理"],
        "uncertain_factors": ["部分细节待核实", "来源权威性存疑", "图文一致性有待验证"],
    }


def _default_details(modal_status: str) -> dict:
    return {
        "text_pattern": "混合型",
        "sentence_structure": "结构多样",
        "lexical_choice": "中性客观词汇为主",
        "information_consistency": "基本一致",
        "source_reliability": "来源可信度存疑",
        "image_analysis": None if modal_status == "text_only" else "图片内容与文本基本一致",
    }
