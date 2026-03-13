import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from services.mock_damf import detect_damf


def test_deterministic():
    """同report_id两次返回完全相同"""
    r1 = detect_damf("RPT-001")
    r2 = detect_damf("RPT-001")
    assert r1 == r2


def test_risk_label_in_enum():
    result = detect_damf("RPT-002")
    assert result["risk_label"] in ("Normal", "High Risk")


def test_confidence_range():
    result = detect_damf("RPT-003")
    assert 0.60 <= result["confidence"] <= 0.99


def test_rationale_is_string():
    result = detect_damf("RPT-004")
    assert isinstance(result["rationale"], str) and len(result["rationale"]) > 10


def test_indicator_scores_7_groups():
    result = detect_damf("RPT-005")
    scores = result.get("indicator_scores", {})
    expected_groups = {"发展能力", "盈利能力", "营运能力", "偿债能力", "风险水平", "股权结构", "治理结构"}
    assert expected_groups == set(scores.keys())
    for v in scores.values():
        assert 0.0 <= v <= 1.0


def test_different_ids_may_differ():
    r1 = detect_damf("RPT-AAAA")
    r2 = detect_damf("RPT-ZZZZ")
    # 至少有某个字段不同（概率极高）
    assert r1 != r2 or r1["rationale"] != r2["rationale"] or r1["confidence"] != r2["confidence"]


def test_method_type_is_damf():
    result = detect_damf("RPT-006")
    assert result["method_type"] == "DAMF-Hybrid"


def test_llm_used_false():
    result = detect_damf("RPT-007")
    assert result["llm_used"] == False
