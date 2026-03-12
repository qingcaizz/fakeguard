"""
数据库连接测试（集成测试）
需要真实 MongoDB 实例运行，默认连接 localhost:27017
运行：pytest tests/test_db_connection.py -v
"""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def test_mongo_ping():
    """验证能连上 MongoDB 并通过 ping 命令。"""
    from pymongo import MongoClient
    from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
    from config import MONGO_URI

    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        client.close()
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        pytest.fail(f"无法连接 MongoDB（{MONGO_URI}）：{e}")


def test_db_read_write():
    """验证能对目标数据库执行写入和读取。"""
    from pymongo import MongoClient
    from pymongo.errors import ServerSelectionTimeoutError
    from config import MONGO_URI, MONGO_DB

    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        db = client[MONGO_DB]

        col = db["_connection_test"]
        col.insert_one({"_test": True})
        doc = col.find_one({"_test": True})
        assert doc is not None, "写入后读取不到文档"
        col.delete_many({"_test": True})

        client.close()
    except ServerSelectionTimeoutError as e:
        pytest.fail(f"无法连接 MongoDB：{e}")


def test_collections_accessible():
    """验证业务集合（posts / predictions / analysis_results）可访问。"""
    from pymongo import MongoClient
    from pymongo.errors import ServerSelectionTimeoutError
    from config import MONGO_URI, MONGO_DB

    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        db = client[MONGO_DB]

        for col_name in ["posts", "predictions", "analysis_results", "api_config"]:
            col = db[col_name]
            count = col.count_documents({})
            assert isinstance(count, int), f"{col_name} count_documents 返回类型异常"

        client.close()
    except ServerSelectionTimeoutError as e:
        pytest.fail(f"无法连接 MongoDB：{e}")
