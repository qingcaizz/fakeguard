import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    with patch("db.get_db") as mock_db:
        task_doc = {
            "task_id": "t1", "task_type": "single", "status": "completed",
            "result_id": "r1", "label": "fake", "fake_prob": 0.75, "real_prob": 0.25,
            "confidence": 0.88, "modal_status": "text_only", "deleted": False,
            "feature_scores": {"text_score": 0.7, "image_score": None, "shared_score": 0.6,
                               "specific_text_score": 0.65, "specific_image_score": None},
            "reasons": {"fake_reasons": ["a","b","c"], "real_reasons": ["d","e","f"],
                        "uncertain_factors": ["g","h","i"]},
            "details": {"text_pattern": "x", "sentence_structure": "y", "lexical_choice": "z",
                        "information_consistency": "a", "source_reliability": "b", "image_analysis": None},
            "risk_warning": "警告",
            "created_at": "2026-03-13T00:00:00+00:00"
        }
        mock_col = MagicMock()
        mock_col.find_one.return_value = task_doc
        find_chain = MagicMock()
        find_chain.__iter__ = MagicMock(return_value=iter([task_doc]))
        mock_col.find.return_value = find_chain
        mock_col.update_one.return_value = MagicMock(matched_count=1)
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst

        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        yield app.test_client()


def test_get_task_ok(client):
    """GET /tasks/t1 返回task基本信息。"""
    resp = client.get("/api/v1/fakenews/tasks/t1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert d["task_id"] == "t1"
    assert "task_type" in d
    assert "status" in d


def test_get_task_not_found(client):
    """task_id不存在应返回404。"""
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        mock_col.find_one.return_value = None
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        c = app.test_client()
        resp = c.get("/api/v1/fakenews/tasks/nonexistent")
        assert resp.status_code == 404


def test_get_result_single_ok(client):
    """GET /results/t1 对单条任务返回完整result文档。"""
    resp = client.get("/api/v1/fakenews/results/t1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert "label" in d
    assert "feature_scores" in d
    assert "reasons" in d


def test_get_result_not_found(client):
    """task_id不存在应返回404。"""
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        mock_col.find_one.return_value = None
        find_chain = MagicMock()
        find_chain.__iter__ = MagicMock(return_value=iter([]))
        mock_col.find.return_value = find_chain
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        c = app.test_client()
        resp = c.get("/api/v1/fakenews/results/nonexistent")
        assert resp.status_code == 404


def test_get_result_batch_returns_list(client):
    """batch任务的results返回列表。"""
    with patch("db.get_db") as mock_db:
        batch_docs = [
            {"task_id": "t2", "result_id": f"r{i}", "task_type": "batch",
             "label": "fake", "feature_scores": {}, "reasons": {}, "details": {},
             "deleted": False} for i in range(3)
        ]
        mock_col = MagicMock()
        mock_col.find_one.return_value = {"task_id": "t2", "task_type": "batch", "status": "completed", "created_at": "x"}
        find_chain = MagicMock()
        find_chain.__iter__ = MagicMock(return_value=iter(batch_docs))
        mock_col.find.return_value = find_chain
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        c = app.test_client()
        resp = c.get("/api/v1/fakenews/results/t2")
        assert resp.status_code == 200
        d = resp.get_json()["data"]
        assert isinstance(d, list)
        assert len(d) == 3


def test_delete_history_ok(client):
    """DELETE /history/r1 逻辑删除成功返回{deleted:true}。"""
    resp = client.delete("/api/v1/fakenews/history/r1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["deleted"] is True
