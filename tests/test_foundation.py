from fastapi.testclient import TestClient

from app.main import app
from app.store import store

client = TestClient(app)


def post(path, body=None, raw=None):
    return client.post(path, json=body) if raw is None else client.post(path, content=raw)


def test_unknown_tool_is_not_found():
    r = post("/tools/nope", {"caller_id": "P001", "role": "parent", "args": {}}).json()
    assert r["ok"] is False and r["error"]["code"] == "not_found"


def test_reset_and_tools_endpoints():
    assert post("/reset").json()["ok"] is True
    assert isinstance(client.get("/tools").json(), list)


def test_now_comes_from_meta_not_clock():
    assert store.now.isoformat() == "2026-12-21T10:00:00+05:30"


def test_data_is_cleaned_on_load():
    assert store.students["ST011"]["name"] == "Aarav Khanna"
    assert len(store.sessions) == 68  # 69 rows in the file, S057 duplicated
    by_id = {e["log_id"]: e for e in store.progress}
    assert by_id["L006"]["date"] == "2026-12-17"
    assert by_id["L010"]["student_id"] == "ST003"