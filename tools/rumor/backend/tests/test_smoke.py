import pytest, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    with patch("db.get_db") as mock_db:
        mock_col = MagicMock()
        mock_col.count_documents.return_value = 0
        find_chain = MagicMock()
        find_chain.sort.return_value = find_chain
        find_chain.skip.return_value = find_chain
        find_chain.limit.return_value = iter([])
        mock_col.find.return_value = find_chain
        mock_col.find_one.return_value = None
        mock_col.insert_one.return_value = MagicMock(inserted_id="abc")
        mock_col.update_one.return_value = MagicMock(matched_count=0)
        mock_analysis_col = MagicMock()
        mock_analysis_col.find_one.return_value = {"result_id": "some-result-id"}
        mock_analysis_col.count_documents.return_value = 0
        mock_analysis_col.find.return_value = find_chain
        db_instance = MagicMock()
        db_instance.__getitem__ = lambda self, k: mock_col
        db_instance.posts = mock_col
        db_instance.predictions = mock_col
        db_instance.analysis_results = mock_analysis_col
        db_instance.api_config = mock_col
        mock_db.return_value = db_instance

        from app import create_app
        app = create_app()
        app.config["TESTING"] = True
        yield app.test_client()


def test_upload_json(client):
    resp = client.post("/api/v1/rumor/data/upload",
                       json=[{"post_id": "p1", "content": "测试帖子"}])
    data = resp.get_json()
    assert resp.status_code == 200
    assert data["code"] == 0


def test_preprocessing_status(client):
    resp = client.get("/api/v1/rumor/data/preprocessing-status")
    assert resp.status_code == 200
    assert resp.get_json()["code"] == 0


def test_results_list(client):
    resp = client.get("/api/v1/rumor/results")
    assert resp.status_code == 200
    assert "items" in resp.get_json()["data"]


def test_graph_mock():
    from services.mock_graph import generate_mock_graph
    g = generate_mock_graph("test123", 30)
    assert "nodes" in g and "links" in g
    assert any(n.get("isSource") for n in g["nodes"])


def test_classify_mock():
    from services.mock_classify import classify_post
    r = classify_post("test123")
    assert r["final_label"] in ["真谣言", "假谣言", "未证实", "非谣言"]
    assert 0 <= r["risk_score"] <= 1


def test_classify_writes_content_preview(client):
    """classify 接口应将 content_preview 写入 analysis_results。"""
    from unittest.mock import patch, MagicMock
    post_doc = {"post_id": "p1", "content": "这是一条很长的帖子内容，超过50个字符的部分应该被截断保存到content_preview字段中"}
    result_doc = {"result_id": "r1"}
    mock_analysis = MagicMock()
    mock_analysis.find_one.return_value = result_doc
    mock_analysis.update_one.return_value = MagicMock(matched_count=1)
    mock_posts = MagicMock()
    mock_posts.find_one.return_value = post_doc
    db_inst = MagicMock()
    db_inst.posts = mock_posts
    db_inst.analysis_results = mock_analysis

    with patch("blueprints.posts.get_db", return_value=db_inst):
        resp = client.post("/api/v1/rumor/posts/p1/classify")
        assert resp.status_code == 200
        # 验证 update_one 被调用，且 $set 中含 content_preview
        call_args = mock_analysis.update_one.call_args
        set_doc = call_args[0][1]["$set"]
        assert "content_preview" in set_doc
        assert len(set_doc["content_preview"]) <= 50


def test_semantic_vector(client):
    resp = client.get("/api/v1/rumor/analysis/some-result-id/semantic-vector")
    data = resp.get_json()
    assert data["code"] == 0
    assert data["data"]["dim"] == 768
    assert len(data["data"]["vector"]) == 768
