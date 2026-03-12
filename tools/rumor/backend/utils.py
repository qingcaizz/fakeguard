import hashlib, uuid
from datetime import datetime, timezone

def make_ok(data=None):
    return {"code": 0, "message": "ok", "request_id": str(uuid.uuid4()), "data": data or {}}

def make_err(code, message):
    return {"code": code, "message": message, "request_id": str(uuid.uuid4()), "data": {}}

def stable_hash(post_id: str) -> int:
    """返回基于 post_id 的稳定整数，用于 Mock 确定性。"""
    return int(hashlib.md5(post_id.encode()).hexdigest(), 16)

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
