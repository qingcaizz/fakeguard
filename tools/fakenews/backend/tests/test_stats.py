import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta


def _make_stats_db(total=100, fake_count=60, real_count=40):
    """构造stats接口所需的mock db。"""
    mock_col = MagicMock()

    # count_documents 根据query参数返回不同值
    def count_side_effect(query=None):
        if not query:
            return total
        label = (query or {}).get("label")
        if label == "fake":
            return fake_count
        if label == "real":
            return real_count
        modal = (query or {}).get("modal_status")
        if modal == "text_only":
            return 70
        if modal == "multimodal":
            return 30
        return total
    mock_col.count_documents.side_effect = count_side_effect

    # 近7天趋势数据
    today = datetime.now(timezone.utc)
    trend_docs = []
    for i in range(6, -1, -1):
        date = today - timedelta(days=i)
        date_str = date.strftime("%Y-%m-%d")
        trend_docs.append({"_id": {"date": date_str, "label": "fake"}, "count": 8})
        trend_docs.append({"_id": {"date": date_str, "label": "real"}, "count": 5})

    # aggregate 返回趋势数据
    mock_col.aggregate.return_value = iter(trend_docs)

    db_inst = MagicMock()
    db_inst.news_items = mock_col
    return db_inst, mock_col


def test_stats_returns_required_fields():
    """GET /stats 响应必须含 total/fake_count/real_count/modal_distribution/daily_trend。"""
    db_inst, _ = _make_stats_db()
    with patch("blueprints.stats.get_db", return_value=db_inst):
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        resp = app.test_client().get("/api/v1/fakenews/stats")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert "total" in d
    assert "fake_count" in d
    assert "real_count" in d
    assert "modal_distribution" in d
    assert "daily_trend" in d


def test_stats_daily_trend_length_7():
    """daily_trend 必须恰好包含7条（近7天）。"""
    db_inst, _ = _make_stats_db()
    with patch("blueprints.stats.get_db", return_value=db_inst):
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        resp = app.test_client().get("/api/v1/fakenews/stats")
    d = resp.get_json()["data"]
    assert len(d["daily_trend"]) == 7


def test_stats_modal_distribution_keys():
    """modal_distribution 必须含 text_only 和 multimodal 两个键。"""
    db_inst, _ = _make_stats_db()
    with patch("blueprints.stats.get_db", return_value=db_inst):
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        resp = app.test_client().get("/api/v1/fakenews/stats")
    d = resp.get_json()["data"]
    assert "text_only" in d["modal_distribution"]
    assert "multimodal" in d["modal_distribution"]


def test_stats_counts_are_integers():
    """total/fake_count/real_count 应为整数。"""
    db_inst, _ = _make_stats_db(total=100, fake_count=60, real_count=40)
    with patch("blueprints.stats.get_db", return_value=db_inst):
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        resp = app.test_client().get("/api/v1/fakenews/stats")
    d = resp.get_json()["data"]
    assert isinstance(d["total"], int)
    assert isinstance(d["fake_count"], int)
    assert isinstance(d["real_count"], int)
