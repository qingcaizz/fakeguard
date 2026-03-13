import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from unittest.mock import patch, MagicMock


def make_client(docs, total=None):
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        find_chain = MagicMock()
        find_chain.sort.return_value = find_chain
        find_chain.skip.return_value = find_chain
        find_chain.limit.return_value = iter(docs)
        mock_col.find.return_value = find_chain
        mock_col.count_documents.return_value = total if total is not None else len(docs)
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst

        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        return app.test_client()


def test_history_returns_items_and_total():
    """GET /history 返回items列表和total。"""
    docs = [{"result_id": f"r{i}", "label": "fake", "deleted": False,
             "created_at": "2026-03-13T00:00:00+00:00"} for i in range(5)]
    c = make_client(docs, total=5)
    resp = c.get("/api/v1/fakenews/history")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert "items" in d
    assert "total" in d


def test_history_label_filter():
    """GET /history?label=fake 传递label筛选参数。"""
    docs = [{"result_id": "r1", "label": "fake", "deleted": False,
             "created_at": "2026-03-13T00:00:00+00:00"}]
    c = make_client(docs, total=1)
    resp = c.get("/api/v1/fakenews/history?label=fake")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["total"] == 1


def test_history_pagination():
    """GET /history?page=2&page_size=5 分页参数有效。"""
    docs = []
    c = make_client(docs, total=0)
    resp = c.get("/api/v1/fakenews/history?page=2&page_size=5")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert "page" in data
    assert data["page"] == 2


def test_history_excludes_deleted():
    """历史记录查询应过滤deleted=true的记录。"""
    docs = [{"result_id": "r1", "label": "real", "deleted": False,
             "created_at": "2026-03-13T00:00:00+00:00"}]
    c = make_client(docs, total=1)
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        find_chain = MagicMock()
        find_chain.sort.return_value = find_chain
        find_chain.skip.return_value = find_chain
        find_chain.limit.return_value = iter(docs)
        mock_col.find.return_value = find_chain
        mock_col.count_documents.return_value = 1
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst
        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        c2 = app.test_client()
        resp = c2.get("/api/v1/fakenews/history")
        assert resp.status_code == 200
        # 验证find被调用，且参数包含deleted筛选
        call_args = mock_col.find.call_args
        query = call_args[0][0] if call_args[0] else call_args[1].get("filter", {})
        assert "deleted" in query or "$and" in str(query) or "deleted" in str(query)
