import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from unittest.mock import patch, MagicMock
from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def make_stats_db():
    db = MagicMock()
    db.reports.aggregate.return_value = iter([
        {"_id": "金融业", "count": 5},
        {"_id": "制造业", "count": 8},
        {"_id": "信息技术", "count": 3},
    ])
    db.fraud_results.count_documents.side_effect = [20, 7, 13]
    db.fraud_results.aggregate.return_value = iter([
        {"_id": "2026-03-07", "count": 2},
        {"_id": "2026-03-08", "count": 3},
        {"_id": "2026-03-09", "count": 1},
        {"_id": "2026-03-10", "count": 4},
        {"_id": "2026-03-11", "count": 2},
        {"_id": "2026-03-12", "count": 5},
        {"_id": "2026-03-13", "count": 3},
    ])
    return db


def test_industry_distribution_ok(client):
    with patch("blueprints.stats.get_db") as mock_db:
        mock_db.return_value = make_stats_db()
        resp = client.get("/api/v1/fraud/stats/industry-distribution")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        items = data["data"]
        assert isinstance(items, list)
        assert len(items) > 0
        # 每项必须有 name 和 value
        for item in items:
            assert "name" in item
            assert "value" in item


def test_industry_distribution_empty(client):
    with patch("blueprints.stats.get_db") as mock_db:
        db = MagicMock()
        db.reports.aggregate.return_value = iter([])
        mock_db.return_value = db
        resp = client.get("/api/v1/fraud/stats/industry-distribution")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert data["data"] == []


def test_risk_overview_ok(client):
    with patch("blueprints.stats.get_db") as mock_db:
        mock_db.return_value = make_stats_db()
        resp = client.get("/api/v1/fraud/stats/risk-overview")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        overview = data["data"]
        assert "total" in overview
        assert "high_risk_count" in overview
        assert "normal_count" in overview
        assert "high_risk_rate" in overview


def test_risk_overview_daily_trend(client):
    with patch("blueprints.stats.get_db") as mock_db:
        mock_db.return_value = make_stats_db()
        resp = client.get("/api/v1/fraud/stats/risk-overview")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "daily_trend" in data["data"]
        trend = data["data"]["daily_trend"]
        assert isinstance(trend, list)
        assert len(trend) == 7
