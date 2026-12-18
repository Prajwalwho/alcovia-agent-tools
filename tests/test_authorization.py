import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


STUDENTS = load("students.json")
PARENTS = load("parents.json")
COACHES = load("coaches.json")
ALL_IDS = [s["student_id"] for s in STUDENTS]


@pytest.fixture(autouse=True)
def clean_state():
    client.post("/reset")


def call(tool, caller_id, role, **args):
    body = {"caller_id": caller_id, "role": role, "args": args}
    return client.post(f"/tools/{tool}", json=body).json()


def all_callers():
    """(caller_id, role, set of student ids they may access) from the RAW files."""
    for s in STUDENTS:
        yield s["student_id"], "teen", {s["student_id"]}
    for p in PARENTS:
        yield p["parent_id"], "parent", set(p["student_ids"])
    for c in COACHES:
        yield c["coach_id"], "coach", set(c["student_ids"])


# ---------- the full permission matrix ----------

def test_every_caller_vs_every_student_roadmap_matrix():
    """33 callers x 15 students: access is allowed exactly when a real relationship exists."""
    for caller_id, role, allowed in all_callers():
        for sid in ALL_IDS:
            r = call("get_roadmap", caller_id, role, student_id=sid)
            if sid in allowed:
                # ST015 is a new joiner with no roadmap: allowed, but nothing to show.
                assert r["ok"] or r["error"]["code"] == "not_found", (caller_id, sid, r)
            else:
                assert r["ok"] is False and r["error"]["code"] == "forbidden", (caller_id, sid, r)


def test_list_students_returns_exactly_the_accessible_students():
    for caller_id, role, allowed in all_callers():
        r = call("list_students", caller_id, role)
        assert r["ok"]
        assert {s["student_id"] for s in r["data"]["students"]} == allowed, caller_id


# ---------- identity ----------

@pytest.mark.parametrize("caller_id,role", [
    ("P001", "teen"),      # parent id claiming to be a teen
    ("ST001", "parent"),   # teen id claiming to be a parent
    ("C01", "parent"),
    ("P001", "coach"),
    ("p001", "parent"),    # caller ids must match exactly
    ("P999", "parent"),    # does not exist
])
def test_caller_must_exist_for_the_claimed_role(caller_id, role):
    r = call("list_students", caller_id, role)
    assert r["ok"] is False and r["error"]["code"] == "forbidden"


# ---------- specific privacy cases ----------

def test_parent_cannot_read_another_familys_roadmap():
    assert call("get_roadmap", "P001", "parent", student_id="ST002")["error"]["code"] == "forbidden"


def test_teen_cannot_read_a_classmate():
    assert call("get_roadmap", "ST001", "teen", student_id="ST002")["error"]["code"] == "forbidden"


def test_coach_cannot_read_another_coachs_student():
    assert call("get_roadmap", "C01", "coach", student_id="ST003")["error"]["code"] == "forbidden"


def test_both_parents_of_a_student_have_access_and_siblings_are_listed():
    assert call("get_roadmap", "P006", "parent", student_id="ST008")["ok"]
    assert call("get_roadmap", "P007", "parent", student_id="ST008")["ok"]
    ids = {s["student_id"] for s in call("list_students", "P004", "parent")["data"]["students"]}
    assert ids == {"ST005", "ST006"}


def test_nonexistent_student_is_not_found():
    assert call("get_roadmap", "P001", "parent", student_id="ST999")["error"]["code"] == "not_found"


def test_new_joiner_without_roadmap_says_so_instead_of_returning_empty():
    r = call("get_roadmap", "P015", "parent", student_id="ST015")
    assert r["ok"] is False and r["error"]["code"] == "not_found"


def test_student_id_in_args_is_normalized_but_still_authorized():
    r = call("get_roadmap", "P001", "parent", student_id=" st001 ")
    assert r["ok"] and r["data"]["student_id"] == "ST001"
    assert call("get_roadmap", "P001", "parent", student_id=" st002 ")["error"]["code"] == "forbidden"


def test_no_private_fields_leak_from_list_students():
    for caller_id, role, _ in all_callers():
        text = json.dumps(call("list_students", caller_id, role))
        assert "phone" not in text and "email" not in text and "90000" not in text
        assert "parent_ids" not in text


# ---------- list_students filter ----------

def test_name_filter_is_case_insensitive_and_whitespace_tolerant():
    r = call("list_students", "C02", "coach", name="  AARAV ")
    assert {s["student_id"] for s in r["data"]["students"]} == {"ST003", "ST011"}


def test_name_filter_cannot_reach_other_families():
    r = call("list_students", "P001", "parent", name="Diya")
    assert r["ok"] and r["data"]["students"] == []


def test_hostile_name_filter_is_just_text():
    r = call("list_students", "P001", "parent", name="' OR 1=1 --")
    assert r["ok"] and r["data"]["students"] == []


# ---------- argument validation ----------

def test_missing_student_id_is_invalid_request():
    assert call("get_roadmap", "P001", "parent")["error"]["code"] == "invalid_request"


def test_non_string_student_id_is_invalid_request():
    assert call("get_roadmap", "P001", "parent", student_id=1)["error"]["code"] == "invalid_request"


def test_unknown_arguments_are_rejected():
    r = call("list_students", "P001", "parent", student_id="ST002")
    assert r["error"]["code"] == "invalid_request"


def test_malformed_requests():
    url = "/tools/list_students"
    assert client.post(url, content="not json").json()["error"]["code"] == "invalid_request"
    assert client.post(url, json=[1]).json()["error"]["code"] == "invalid_request"
    assert client.post(url, json={"role": "parent", "args": {}}).json()["error"]["code"] == "invalid_request"
    assert client.post(url, json={"caller_id": "P001", "role": "admin", "args": {}}).json()["error"]["code"] == "invalid_request"
    assert client.post(url, json={"caller_id": "P001", "role": "parent", "args": "x"}).json()["error"]["code"] == "invalid_request"


# ---------- the provided samples ----------

@pytest.mark.parametrize("sample", [
    s for s in load("sample_calls.json") if s["tool"] in ("list_students", "get_roadmap")
])
def test_sample_calls_match(sample):
    req = sample["request"]
    actual = client.post(f"/tools/{sample['tool']}", json=req).json()
    assert actual == sample["response"]