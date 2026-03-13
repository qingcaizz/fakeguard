import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from unittest.mock import patch, MagicMock

# 蓝图已 from db import get_db，必须 patch 蓝图模块内的绑定名
HISTORY_PATCH = "blueprints.history.get_db"


def _make_mock_db(docs, total):
    mock_col = MagicMock()
    find_chain = MagicMock()
    find_chain.sort.return_value = find_chain
    find_chain.skip.return_value = find_chain
    find_chain.limit.return_value = iter(docs)
    mock_col.find.return_value = find_chain
    mock_col.count_documents.return_value = total
    db_inst = MagicMock()
    db_inst.news_items = mock_col
    return db_inst, mock_col


@pytest.fixture
def app():
    from app import create_app
    a = create_app()
    a.config["TESTING"] = True
    return a


def test_history_returns_items_and_total(app):
    """GET /history 返回items列表和total。"""
    docs = [{"result_id": f"r{i}", "label": "fake", "deleted": False,
             "created_at": "2026-03-13T00:00:00+00:00"} for i in range(5)]
    db_inst, _ = _make_mock_db(docs, 5)
    with patch(HISTORY_PATCH, return_value=db_inst):
        resp = app.test_client().get("/api/v1/fakenews/history")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert "items" in d
    assert "total" in d
    assert d["total"] == 5


def test_history_label_filter(app):
    """GET /history?label=fake 传递label筛选参数。"""
    docs = [{"result_id": "r1", "label": "fake", "deleted": False,
             "created_at": "2026-03-13T00:00:00+00:00"}]
    db_inst, mock_col = _make_mock_db(docs, 1)
    with patch(HISTORY_PATCH, return_value=db_inst):
        resp = app.test_client().get("/api/v1/fakenews/history?label=fake")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["total"] == 1


def test_history_pagination(app):
    """GET /history?page=2&page_size=5 分页参数有效。"""
    db_inst, _ = _make_mock_db([], 0)
    with patch(HISTORY_PATCH, return_value=db_inst):
        resp = app.test_client().get("/api/v1/fakenews/history?page=2&page_size=5")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert "page" in data
    assert data["page"] == 2


def test_history_excludes_deleted(app):
    """历史记录查询应过滤deleted=true的记录。"""
    docs = [{"result_id": "r1", "label": "real", "deleted": False,
             "created_at": "2026-03-13T00:00:00+00:00"}]
    db_inst, mock_col = _make_mock_db(docs, 1)
    with patch(HISTORY_PATCH, return_value=db_inst):
        resp = app.test_client().get("/api/v1/fakenews/history")
    assert resp.status_code == 200
    call_args = mock_col.find.call_args
    query = call_args[0][0]
    assert "deleted" in query
