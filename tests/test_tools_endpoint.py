import json

import pytest

from helpers import call, client, load
from app.store import ACTION_LOG

TOOL_NAMES = {
    "list_students", "get_roadmap", "list_sessions", "get_progress",
    "search_faqs", "reschedule_session", "escalate_to_coach", "log_feedback",
}
ERROR_CODES = {"forbidden", "not_found", "invalid_request", "needs_clarification"}


def tools():
    return client.get("/tools").json()


def test_exactly_the_eight_tools_exist():
    assert {t["name"] for t in tools()} == TOOL_NAMES
    assert len(tools()) == 8


@pytest.mark.parametrize("tool", tools(), ids=lambda t: t["name"])
def test_each_tool_is_described_for_a_model(tool):
    assert len(tool["description"]) > 150
    for code in ERROR_CODES:
        assert code in tool["description"]
    schema = tool["input_schema"]
    assert schema == tool["parameters"]
    assert schema["type"] == "object" and schema["additionalProperties"] is False
    assert set(schema.get("required", [])) <= set(schema["properties"])
    for name, prop in schema["properties"].items():
        assert prop.get("type") == "string" and prop.get("description"), name


def test_action_tools_tell_the_model_to_be_careful():
    by_name = {t["name"]: t["description"] for t in tools()}
    assert "confirmed" in by_name["reschedule_session"]
    assert "escalate_to_coach" in by_name["log_feedback"]
    assert "list_sessions" in by_name["search_faqs"]


def test_every_tool_in_the_sample_calls_is_exposed():
    assert {s["tool"] for s in load("sample_calls.json")} == TOOL_NAMES


@pytest.mark.parametrize("tool", sorted(TOOL_NAMES))
def test_garbage_arguments_never_crash_and_never_act(tool):
    props = next(t for t in tools() if t["name"] == tool)["input_schema"]["properties"]
    for prop in props:
        for bad in (None, 123, True, [], {}, "x" * 5000, "'; DROP TABLE students; --", "../../etc/passwd"):
            r = call(tool, "C01", "coach", **{prop: bad})
            assert isinstance(r["ok"], bool)
            if not r["ok"]:
                assert r["error"]["code"] in ERROR_CODES
                assert isinstance(r["error"]["message"], str) and r["error"]["message"]
    assert ACTION_LOG.read_text(encoding="utf-8").strip() == ""


def test_every_response_has_the_documented_envelope():
    ok = call("list_students", "P001", "parent")
    bad = call("get_roadmap", "P001", "parent", student_id="ST002")
    assert set(ok) == {"ok", "data"} and set(bad) == {"ok", "error"}
    assert set(bad["error"]) == {"code", "message"}