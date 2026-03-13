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


def make_mock_db():
    db = MagicMock()
    db.reports.find_one.return_value = None
    db.reports.insert_one.return_value = MagicMock(inserted_id="fake_id")
    db.reports.count_documents.return_value = 0
    db.reports.find.return_value = iter([])
    db.indicators.find_one.return_value = None
    db.indicators.update_one.return_value = None
    db.chapters.insert_many.return_value = None
    db.chapters.find.return_value = iter([])
    return db


def test_upload_report_ok(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        mock_get_db.return_value = db
        resp = client.post("/api/v1/fraud/reports/upload", json={
            "security_code": "600000",
            "security_name": "浦发银行",
            "industry_type": "金融业",
            "report_year": 2023
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["code"] == 0
        assert "report_id" in data["data"]


def test_upload_report_missing_field(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        mock_get_db.return_value = make_mock_db()
        resp = client.post("/api/v1/fraud/reports/upload", json={
            "security_name": "浦发银行"
        })
        assert resp.status_code == 400


def test_upload_indicators_ok(client):
    report_id = "test-report-001"
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.find_one.return_value = {"report_id": report_id}
        mock_get_db.return_value = db
        resp = client.post(f"/api/v1/fraud/reports/{report_id}/upload-indicators", json={
            "development_indicators": {"total_asset_growth": 0.12},
            "profitability_indicators": {"roe": 0.15},
            "operation_indicators": {"receivable_turnover": 8.5},
            "solvency_indicators": {"current_ratio": 1.8},
            "risk_indicators": {"financial_leverage": 1.3},
            "ownership_indicators": {"management_share_ratio": 0.05},
            "governance_indicators": {"independent_director_ratio": 0.33}
        })
        assert resp.status_code == 200
        assert resp.get_json()["code"] == 0


def test_upload_indicators_missing_report(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.find_one.return_value = None
        mock_get_db.return_value = db
        resp = client.post("/api/v1/fraud/reports/nonexistent/upload-indicators", json={})
        assert resp.status_code == 404


def test_extract_chapters_ok(client):
    report_id = "test-report-002"
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.find_one.return_value = {"report_id": report_id}
        mock_get_db.return_value = db
        resp = client.post(f"/api/v1/fraud/reports/{report_id}/extract-chapters", json={
            "chapter_types": ["MD&A", "审计意见"]
        })
        assert resp.status_code == 202
        data = resp.get_json()
        assert data["code"] == 0
        assert "task_id" in data["data"]


def test_list_reports_ok(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.count_documents.return_value = 2
        db.reports.find.return_value = iter([
            {"report_id": "r1", "security_name": "浦发银行", "security_code": "600000",
             "industry_type": "金融业", "report_year": 2023, "uploaded_at": "2026-01-01"},
            {"report_id": "r2", "security_name": "贵州茅台", "security_code": "600519",
             "industry_type": "食品饮料", "report_year": 2022, "uploaded_at": "2026-01-02"},
        ])
        mock_get_db.return_value = db
        resp = client.get("/api/v1/fraud/reports")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert isinstance(data["data"]["items"], list)


def test_list_reports_search(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.count_documents.return_value = 1
        db.reports.find.return_value = iter([
            {"report_id": "r1", "security_name": "浦发银行", "security_code": "600000",
             "industry_type": "金融业", "report_year": 2023, "uploaded_at": "2026-01-01"}
        ])
        mock_get_db.return_value = db
        resp = client.get("/api/v1/fraud/reports?security_name=浦发银行")
        assert resp.status_code == 200


def test_get_report_ok(client):
    report_id = "test-report-003"
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.find_one.return_value = {
            "report_id": report_id, "security_name": "测试公司",
            "security_code": "000001", "industry_type": "制造业", "report_year": 2023
        }
        db.indicators.find_one.return_value = {"report_id": report_id, "development_indicators": {}}
        db.chapters.find.return_value = iter([])
        mock_get_db.return_value = db
        resp = client.get(f"/api/v1/fraud/reports/{report_id}")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["data"]["report_id"] == report_id


def test_get_report_not_found(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.find_one.return_value = None
        mock_get_db.return_value = db
        resp = client.get("/api/v1/fraud/reports/nonexistent-id")
        assert resp.status_code == 404


def test_list_reports_pagination(client):
    with patch("blueprints.reports.get_db") as mock_get_db:
        db = make_mock_db()
        db.reports.count_documents.return_value = 0
        db.reports.find.return_value = iter([])
        mock_get_db.return_value = db
        resp = client.get("/api/v1/fraud/reports?page=2&page_size=5")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["data"]["page"] == 2
        assert data["data"]["page_size"] == 5
