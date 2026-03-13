import pytest, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        mock_col.insert_one.return_value = MagicMock(inserted_id="abc")
        db_inst = MagicMock()
        db_inst.news_items = mock_col
        mock_db.return_value = db_inst

        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        yield app.test_client()


def test_single_detect_ok(client):
    """单条检测成功返回task_id/result_id/label。"""
    resp = client.post("/api/v1/fakenews/detect",
                       json={"text": "这是一条测试新闻内容"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert "task_id" in d
    assert "result_id" in d
    assert d["label"] in ["fake", "real"]


def test_single_no_text_returns_400(client):
    """缺少text字段应返回400。"""
    resp = client.post("/api/v1/fakenews/detect", json={})
    assert resp.status_code == 400
    assert resp.get_json()["code"] != 0


def test_single_with_image_multimodal(client):
    """提供image时modal_status应为multimodal。"""
    resp = client.post("/api/v1/fakenews/detect",
                       json={"text": "测试", "image": {"url": "http://example.com/img.jpg"}})
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["modal_status"] == "multimodal"


def test_single_no_image_text_only(client):
    """不提供image时modal_status应为text_only。"""
    resp = client.post("/api/v1/fakenews/detect",
                       json={"text": "测试内容无图片"})
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["modal_status"] == "text_only"


def test_single_result_has_feature_scores(client):
    """响应中应包含feature_scores字段。"""
    resp = client.post("/api/v1/fakenews/detect",
                       json={"text": "测试内容"})
    assert resp.status_code == 200
    d = resp.get_json()["data"]
    assert "feature_scores" in d
    assert "text_score" in d["feature_scores"]


def test_batch_detect_ok(client):
    """批量检测成功返回results列表和total。"""
    items = [{"text": f"新闻{i}"} for i in range(3)]
    resp = client.post("/api/v1/fakenews/detect/batch",
                       json={"items": items})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 0
    d = data["data"]
    assert "task_id" in d
    assert len(d["results"]) == 3
    assert d["total"] == 3


def test_batch_over_limit_returns_400(client):
    """超过50条应返回400。"""
    items = [{"text": f"新闻{i}"} for i in range(51)]
    resp = client.post("/api/v1/fakenews/detect/batch",
                       json={"items": items})
    assert resp.status_code == 400


def test_batch_empty_items_returns_400(client):
    """空items列表应返回400。"""
    resp = client.post("/api/v1/fakenews/detect/batch",
                       json={"items": []})
    assert resp.status_code == 400
