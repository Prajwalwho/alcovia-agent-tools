import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def call(tool, caller_id, role, **args):
    body = {"caller_id": caller_id, "role": role, "args": args}
    return client.post(f"/tools/{tool}", json=body).json()


def all_callers():
    """(caller_id, role, accessible student ids) built from the RAW files."""
    for s in load("students.json"):
        yield s["student_id"], "teen", {s["student_id"]}
    for p in load("parents.json"):
        yield p["parent_id"], "parent", set(p["student_ids"])
    for c in load("coaches.json"):
        yield c["coach_id"], "coach", set(c["student_ids"])