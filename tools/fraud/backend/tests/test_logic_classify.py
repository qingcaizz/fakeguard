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


def make_db(report_exists=True):
    db = MagicMock()
    if report_exists:
        db.reports.find_one.return_value = {
            "report_id": "RPT-001",
            "security_name": "测试公司",
            "security_code": "000001",
            "industry_type": "制造业",
            "report_year": 2023
        }
    else:
        db.reports.find_one.return_value = None
    db.chapters.find.return_value = iter([
        {"chapter_type": "MD&A", "content": "营收增长12%，净利润增长8%"}
    ])
    db.logic_items.insert_one.return_value = MagicMock()
    db.logic_items.find_one.return_value = {
        "logic_id": "L001",
        "report_id": "RPT-001",
        "logic_content": "分析结论：未发现重大舞弊风险",
        "model_name": "mock",
        "generate_time": "2026-01-01T00:00:00Z"
    }
    db.fraud_results.insert_one.return_value = MagicMock()
    db.fraud_results.find_one.return_value = {
        "result_id": "RES-001",
        "report_id": "RPT-001",
        "method_type": "DAMF-Hybrid",
        "risk_label": "Normal",
        "confidence": 0.85,
        "rationale": "测试理由",
        "llm_used": False
    }
    db.fraud_results.count_documents.return_value = 1
    db.fraud_results.find.return_value = iter([{
        "result_id": "RES-001",
        "report_id": "RPT-001",
        "method_type": "DAMF-Hybrid",
        "risk_label": "Normal",
        "confidence": 0.85
    }])
    return db


def test_generate_logic_ok_mock(client):
    """无API key时回退mock，返回200"""
    with patch("blueprints.logic.get_db") as mock_db, \
         patch("blueprints.logic.OPENROUTER_API_KEY", ""):
        mock_db.return_value = make_db()
        resp = client.post("/api/v1/fraud/reports/RPT-001/generate-logic", json={
            "chapter_types": ["MD&A"],
            "model_name": "qwen/qwen2.5-72b-instruct:free"
        })
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert "logic_content" in data["data"]
        assert len(data["data"]["logic_content"]) > 10


def test_generate_logic_missing_report(client):
    with patch("blueprints.logic.get_db") as mock_db:
        mock_db.return_value = make_db(report_exists=False)
        resp = client.post("/api/v1/fraud/reports/NONEXIST/generate-logic", json={})
        assert resp.status_code == 404


def test_classify_llm_ok_mock(client):
    """无API key时LLM-CoT回退mock"""
    with patch("blueprints.classify.get_db") as mock_db, \
         patch("blueprints.classify.OPENROUTER_API_KEY", ""):
        mock_db.return_value = make_db()
        resp = client.post("/api/v1/fraud/reports/RPT-001/classify/llm", json={})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert data["data"]["risk_label"] in ("Normal", "High Risk")
        assert "confidence" in data["data"]
        assert "rationale" in data["data"]
        assert data["data"]["method_type"] == "LLM-CoT"


def test_classify_llm_missing_report(client):
    with patch("blueprints.classify.get_db") as mock_db:
        mock_db.return_value = make_db(report_exists=False)
        resp = client.post("/api/v1/fraud/reports/NONEXIST/classify/llm", json={})
        assert resp.status_code == 404


def test_classify_damf_ok(client):
    with patch("blueprints.classify.get_db") as mock_db:
        mock_db.return_value = make_db()
        resp = client.post("/api/v1/fraud/reports/RPT-001/classify/damf", json={})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert data["data"]["method_type"] == "DAMF-Hybrid"
        assert data["data"]["risk_label"] in ("Normal", "High Risk")


def test_classify_damf_missing_report(client):
    with patch("blueprints.classify.get_db") as mock_db:
        mock_db.return_value = make_db(report_exists=False)
        resp = client.post("/api/v1/fraud/reports/NONEXIST/classify/damf", json={})
        assert resp.status_code == 404


def test_list_results_ok(client):
    with patch("blueprints.classify.get_db") as mock_db:
        mock_db.return_value = make_db()
        resp = client.get("/api/v1/fraud/results")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert isinstance(data["data"]["items"], list)


def test_get_result_ok(client):
    with patch("blueprints.classify.get_db") as mock_db:
        mock_db.return_value = make_db()
        resp = client.get("/api/v1/fraud/results/RES-001")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["code"] == 0
        assert data["data"]["result_id"] == "RES-001"
