"""
谣言检测 LLM 六维理由生成服务
两阶段六维度，通过 OpenRouter 调用（OpenAI 兼容格式）
Prompt 版本：v1
"""
import json
import threading as _threading
from openai import OpenAI
from config import OPENROUTER_API_KEY, OPENROUTER_MODEL
from utils import now_iso

_client = None
_client_lock = _threading.Lock()

def _get_client():
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = OpenAI(
                    api_key=OPENROUTER_API_KEY,
                    base_url="https://openrouter.ai/api/v1"
                )
    return _client

def _call(system_prompt: str, user_msg: str) -> str:
    client = _get_client()
    resp = client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_msg}
        ],
        temperature=0.3,
        max_tokens=500
    )
    return resp.choices[0].message.content.strip()

def _extract_rationale(text: str) -> str:
    try:
        obj = json.loads(text)
        return obj.get("analysis_rationale", text)
    except Exception:
        return text


def generate_llm_rationales(content: str, publisher_info: dict) -> dict:
    C = content
    U = str(publisher_info) if publisher_info else "无发布者信息"

    R1 = _extract_rationale(_call(
        system_prompt="你是一名专业的事实核查专家，善于识别信息来源的可靠性与背景信息的一致性。",
        user_msg=f"请对以下帖子进行来源审查与背景核查，综合评估其可信度。\n\n帖子内容：{C}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    R2 = _extract_rationale(_call(
        system_prompt="你是一名专业的语义和话术分析专家，擅长识别极端化、绝对化及煽动性语言。",
        user_msg=f"请识别以下帖子中的极端语言和煽动性词汇，分析其话术特征。\n\n帖子内容：{C}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    R3 = _extract_rationale(_call(
        system_prompt="你是一名专业的逻辑分析专家，善于拆解论点、识别逻辑谬误与常识性错误。",
        user_msg=f"请对以下帖子进行论点拆解与逻辑审查，识别其中的逻辑漏洞和常识矛盾。\n\n帖子内容：{C}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    stage2_context = f"帖子内容：{C}\n\n发布者信息：{U}\n\n阶段一分析结果：\nR1（来源背景）：{R1}\nR2（极端语言）：{R2}\nR3（逻辑一致性）：{R3}"

    R4 = _extract_rationale(_call(
        system_prompt="你是一名网络行为和心理画像分析专家，善于通过内容与行为模式推演传播动机。",
        user_msg=f"请结合以下信息推演发布者的传播动机与意图。\n\n{stage2_context}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    R5 = _extract_rationale(_call(
        system_prompt="你是一名情感与语义分析专家，擅长识别文本的情感倾向和情绪价值。",
        user_msg=f"请分析以下帖子的情感倾向与情绪价值，评估其情感煽动性。\n\n{stage2_context}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    R6 = _extract_rationale(_call(
        system_prompt="你是一名信源评估专家，善于综合评估信息发布者的可信度等级（高/中/低）。",
        user_msg=f"请综合评估以下发布者的可信度，给出高/中/低三级评定并说明理由。\n\n{stage2_context}\n\n请以JSON格式输出：{{\"analysis_rationale\": \"你的分析\"}}"
    ))

    return {
        "stage_1_fact_review": {
            "source_background": R1,
            "emotional_words": R2,
            "logic_fallacy": R3
        },
        "stage_2_user_review": {
            "publisher_motivation": R4,
            "emotion_incitation": R5,
            "credibility": R6
        },
        "model_name": OPENROUTER_MODEL,
        "prompt_version": "v1",
        "generated_at": now_iso()
    }
