import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def test_deterministic():
    """同一输入两次调用返回完全相同结果。"""
    from services.mock_detect import detect_news
    r1 = detect_news("这是一条测试新闻，内容很长")
    r2 = detect_news("这是一条测试新闻，内容很长")
    assert r1 == r2


def test_label_in_enum():
    """label必须是fake或real之一。"""
    from services.mock_detect import detect_news
    r = detect_news("测试内容")
    assert r["label"] in ["fake", "real"]


def test_prob_sum_to_one():
    """fake_prob + real_prob 应约等于 1.0。"""
    from services.mock_detect import detect_news
    r = detect_news("测试内容")
    assert abs(r["fake_prob"] + r["real_prob"] - 1.0) < 0.0001


def test_confidence_range():
    """confidence 应在 [0.55, 0.99] 范围内。"""
    from services.mock_detect import detect_news
    r = detect_news("测试内容")
    assert 0.55 <= r["confidence"] <= 0.99


def test_text_only_no_image_scores():
    """text_only模式下，image_score和specific_image_score应为None。"""
    from services.mock_detect import detect_news
    r = detect_news("测试内容", modal_status="text_only")
    assert r["feature_scores"]["image_score"] is None
    assert r["feature_scores"]["specific_image_score"] is None


def test_multimodal_has_image_scores():
    """multimodal模式下，image_score和specific_image_score不为None。"""
    from services.mock_detect import detect_news
    r = detect_news("测试内容", modal_status="multimodal")
    assert r["feature_scores"]["image_score"] is not None
    assert r["feature_scores"]["specific_image_score"] is not None


def test_reasons_structure():
    """reasons字段包含fake_reasons/real_reasons/uncertain_factors各3条。"""
    from services.mock_detect import detect_news
    r = detect_news("测试内容")
    assert len(r["reasons"]["fake_reasons"]) == 3
    assert len(r["reasons"]["real_reasons"]) == 3
    assert len(r["reasons"]["uncertain_factors"]) == 3


def test_risk_warning_for_fake():
    """label=fake时risk_warning不为None，label=real时为None。"""
    from services.mock_detect import detect_news
    found_fake = False
    for seed in ["造假新闻内容abc", "fake_seed_xyz", "虚假信息传播test", "abc123", "xyz789", "test001"]:
        r = detect_news(seed)
        if r["label"] == "fake":
            assert r["risk_warning"] is not None
            found_fake = True
            break
    else:
        pytest.fail("未能找到产生fake标签的测试输入，请更新seed列表")

    found_real = False
    for seed in ["真实新闻内容def", "real_seed_123", "可靠信息来源ghi", "def456", "uvw000", "test002"]:
        r = detect_news(seed)
        if r["label"] == "real":
            assert r["risk_warning"] is None
            found_real = True
            break
    else:
        pytest.fail("未能找到产生real标签的测试输入，请更新seed列表")
