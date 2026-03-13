import json
import requests
from config import OPENROUTER_API_KEY, OPENROUTER_TEXT_MODEL
from utils import stable_hash, now_iso

LOGIC_SYSTEM_PROMPT = """你是一个专业的财务审计AI。请对上市公司财务报告进行深度原理性说明分析。

请从以下5个维度进行分析：
1. 营收增长与现金流背离分析
2. 存货周转异常评估
3. 关联交易商业实质核查
4. 平滑利润识别
5. 虚增收入信号检测

输出要求：详细的逻辑推演说明，面向审计专业人员，约400-600字。只输出分析文本，不要输出JSON。"""

COT_SYSTEM_PROMPT = """你是一个专业的财务舞弊识别AI。基于原理性说明和财务摘要，进行链式推理后输出判别结论。

输出格式（必须是合法JSON，无其他内容）：
{
  "risk_label": "Normal" 或 "High Risk",
  "confidence": 0~1的小数,
  "rationale": "判别理由（2-3句话）"
}"""

MOCK_LOGIC_TEMPLATES = [
    "财务分析显示，该公司营收增长与经营现金流基本匹配，未发现明显背离。存货周转率处于行业合理区间（8.2次/年），无积压迹象。关联交易占比5.3%，规模合理，具备商业实质。利润波动幅度在正常范围内，无平滑利润迹象。综合来看，该公司财务报告质量较高，舞弊风险较低。",
    "分析发现，营收增速（18%）与经营现金流增速（3%）出现一定背离，需重点关注应收账款质量。存货增长率（22%）明显高于营收增长率（18%），存在潜在减值风险。关联交易金额较大（占营收15%），商业实质有待进一步核查。利润表呈现较为平滑的增长曲线，与行业波动规律不符，建议深入审查会计政策选择。",
    "该公司存在若干值得关注的财务异常信号：应收账款余额持续攀升，与营收增速严重背离；存货周转天数较去年同期延长25天；关联方交易定价明显偏离市场价格。综合多项指标，建议审计人员重点关注收入确认时点及存货估值的合规性。",
]

MOCK_COT_RESULTS = [
    {"risk_label": "Normal", "confidence": 0.82, "rationale": "基于原理性说明，财务指标整体正常，现金流与利润匹配度良好，未发现重大舞弊特征。"},
    {"risk_label": "High Risk", "confidence": 0.78, "rationale": "存货周转异常、应收账款快速增长及关联交易定价偏差等多项风险因素并发，建议重点复核。"},
    {"risk_label": "Normal", "confidence": 0.91, "rationale": "财务报告各项指标符合行业规律，盈利质量较高，审计意见为标准无保留意见。"},
]


def _mock_logic(report: dict) -> dict:
    h = stable_hash(report.get("report_id", "") + "|LOGIC")
    content = MOCK_LOGIC_TEMPLATES[h % len(MOCK_LOGIC_TEMPLATES)]
    return {
        "logic_content": content,
        "model_name": "mock",
        "prompt_version": "v1",
        "llm_used": False,
        "generate_time": now_iso(),
    }


def _mock_cot(report: dict) -> dict:
    h = stable_hash(report.get("report_id", "") + "|COT")
    r = MOCK_COT_RESULTS[h % len(MOCK_COT_RESULTS)]
    return {**r, "llm_used": False, "model_name": "mock"}


def generate_logic(report: dict, chapter_content: str, model_name: str = None) -> dict:
    if not OPENROUTER_API_KEY:
        return _mock_logic(report)

    model = model_name or OPENROUTER_TEXT_MODEL
    user_msg = (
        f"公司：{report.get('security_name')}（{report.get('security_code')}），"
        f"{report.get('industry_type')}，{report.get('report_year')}年报\n\n"
        f"章节内容摘要：\n{chapter_content[:2000]}"
    )
    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:5003",
                "X-Title": "Fraud Detector"
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": LOGIC_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg}
                ],
                "temperature": 0.3,
                "max_tokens": 1024,
            },
            timeout=60
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"].strip()
        return {
            "logic_content": content,
            "model_name": model,
            "prompt_version": "v1",
            "llm_used": True,
            "generate_time": now_iso(),
        }
    except Exception as e:
        print(f"[LLM logic] 调用失败，回退mock: {e}")
        result = _mock_logic(report)
        result["llm_used"] = False
        result["llm_fallback_reason"] = str(e)[:100]
        return result


def classify_cot(report: dict, logic_content: str, model_name: str = None) -> dict:
    if not OPENROUTER_API_KEY:
        return _mock_cot(report)

    model = model_name or OPENROUTER_TEXT_MODEL
    indicators_summary = f"证券代码：{report.get('security_code')}，行业：{report.get('industry_type')}，年度：{report.get('report_year')}"
    user_msg = (
        f"原理性说明：\n{logic_content[:1500]}\n\n"
        f"财务基本信息：{indicators_summary}\n\n"
        "请严格按照JSON格式输出判别结论，不要有任何额外文字。"
    )
    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:5003",
                "X-Title": "Fraud Detector"
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": COT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg}
                ],
                "temperature": 0.1,
                "max_tokens": 256,
            },
            timeout=60
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"].strip()
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start == -1:
            raise ValueError("LLM未返回JSON")
        result = json.loads(raw[start:end])
        return {
            "risk_label": result.get("risk_label", "Normal"),
            "confidence": round(float(result.get("confidence", 0.75)), 4),
            "rationale": result.get("rationale", ""),
            "llm_used": True,
            "model_name": model,
        }
    except Exception as e:
        print(f"[LLM CoT] 调用失败，回退mock: {e}")
        result = _mock_cot(report)
        result["llm_used"] = False
        result["llm_fallback_reason"] = str(e)[:100]
        return result
