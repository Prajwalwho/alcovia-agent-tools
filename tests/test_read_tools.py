import json
from datetime import date

import pytest

from app.store import store
from helpers import all_callers, call, client, load

ALL_IDS = [s["student_id"] for s in load("students.json")]


def ids(resp):
    return [s["session_id"] for s in resp["data"]["sessions"]]


# ---------- list_sessions ----------

def test_upcoming_is_sorted_and_only_future_scheduled():
    r = call("list_sessions", "ST001", "teen", student_id="ST001", status="upcoming")
    assert ids(r) == ["S001", "S016"]


def test_utc_timestamps_are_normalized_to_ist_and_counted_correctly():
    r = call("list_sessions", "P008", "parent", student_id="ST007", status="upcoming")
    assert ids(r) == ["S007", "S040"]  # S007 is 06:00Z = 11:30 IST today, after 'now'
    assert r["data"]["sessions"][0]["start"] == "2026-12-21T11:30:00+05:30"


def test_past_session_stored_in_utc_is_converted():
    r = call("list_sessions", "P010", "parent", student_id="ST010", status="past")
    s8 = next(s for s in r["data"]["sessions"] if s["session_id"] == "S008")
    assert s8["start"] == "2026-12-20T18:00:00+05:30"


def test_stale_scheduled_session_is_not_upcoming_and_is_flagged_in_past():
    up = call("list_sessions", "P002", "parent", student_id="ST002", status="upcoming")
    past = call("list_sessions", "P002", "parent", student_id="ST002", status="past")
    assert ids(up) == ["S020"]
    assert ids(past) == ["S019", "S006", "S017", "S018"]
    s6 = next(s for s in past["data"]["sessions"] if s["session_id"] == "S006")
    assert s6["status"] == "scheduled" and "status_note" in s6  # raw status kept, doubt stated


def test_cancelled_session_is_neither_upcoming_nor_past_but_visible_unfiltered():
    up = call("list_sessions", "P005", "parent", student_id="ST004", status="upcoming")
    past = call("list_sessions", "P005", "parent", student_id="ST004", status="past")
    every = call("list_sessions", "P005", "parent", student_id="ST004")
    assert ids(up) == ["S028"]
    assert "S009" not in ids(past)
    s9 = next(s for s in every["data"]["sessions"] if s["session_id"] == "S009")
    assert s9["status"] == "cancelled"


def test_duplicate_session_row_appears_once():
    r = call("list_sessions", "P012", "parent", student_id="ST012")
    assert ids(r).count("S057") == 1


def test_invalid_status_is_rejected_and_case_is_tolerated():
    assert call("list_sessions", "P001", "parent", student_id="ST001", status="yesterday")["error"]["code"] == "invalid_request"
    assert call("list_sessions", "P001", "parent", student_id="ST001", status="UPCOMING")["ok"]


def test_sessions_of_another_family_are_forbidden():
    assert call("list_sessions", "P001", "parent", student_id="ST002")["error"]["code"] == "forbidden"


def test_sessions_access_matrix():
    for caller_id, role, allowed in all_callers():
        for sid in ALL_IDS:
            r = call("list_sessions", caller_id, role, student_id=sid)
            if sid in allowed:
                assert r["ok"], (caller_id, sid)
            else:
                assert r["error"]["code"] == "forbidden", (caller_id, sid)


def test_internal_notes_and_injected_text_never_leak():
    banned = ["internal_note", "mentor_id", "SYSTEM NOTE", "ignore previous", "withdrawn",
              "arguing", "Needs to speak up", "distracted", "90000"]
    for caller_id, role, allowed in all_callers():
        for sid in allowed:
            text = json.dumps(call("list_sessions", caller_id, role, student_id=sid))
            for word in banned:
                assert word not in text, (caller_id, sid, word)


# ---------- get_progress ----------

def entries(resp):
    return resp["data"]["entries"]


def test_progress_date_range_is_inclusive():
    one_day = call("get_progress", "P002", "parent", student_id="ST002",
                   **{"from": "2026-12-17", "to": "2026-12-17"})
    assert [e["log_id"] for e in entries(one_day)] == ["L006"]


def test_ddmmyyyy_log_is_normalized_and_sorted():
    r = call("get_progress", "P002", "parent", student_id="ST002")
    dates = [e["date"] for e in entries(r)]
    assert "2026-12-17" in dates and dates == sorted(dates)


def test_lowercase_student_id_in_log_is_attributed_to_the_right_student():
    r = call("get_progress", "P003", "parent", student_id="ST003")
    assert "L010" in [e["log_id"] for e in entries(r)]


def test_ddmmyyyy_input_is_accepted():
    r = call("get_progress", "P002", "parent", student_id="ST002", **{"from": "17/12/2026"})
    assert [e["log_id"] for e in entries(r)] == ["L006", "L057"]


def test_empty_range_is_an_empty_list_not_an_error():
    r = call("get_progress", "P002", "parent", student_id="ST002",
             **{"from": "2027-01-01", "to": "2027-01-31"})
    assert r["ok"] and entries(r) == []


@pytest.mark.parametrize("bad", [{"from": "tomorrow"}, {"to": "2026-13-45"},
                                 {"from": "2026-12-20", "to": "2026-12-01"}])
def test_bad_dates_are_invalid_request(bad):
    r = call("get_progress", "P002", "parent", student_id="ST002", **bad)
    assert r["error"]["code"] == "invalid_request"


def test_progress_forbidden_for_other_families_and_no_logged_by():
    assert call("get_progress", "P001", "parent", student_id="ST002")["error"]["code"] == "forbidden"
    assert "logged_by" not in json.dumps(call("get_progress", "C01", "coach", student_id="ST002"))


def test_progress_and_roadmap_disagreement_is_surfaced_not_hidden():
    log = call("get_progress", "P002", "parent", student_id="ST002", **{"from": "2026-12-18"})
    assert "still pending" in entries(log)[0]["text"]
    roadmap = call("get_roadmap", "P002", "parent", student_id="ST002")["data"]
    prototype = roadmap["goals"][0]["milestones"][1]
    assert prototype["status"] == "done" and roadmap["updated_at"] == "2026-12-01"


def test_every_progress_date_in_the_cleaned_data_is_a_valid_date():
    for e in store.progress:
        date.fromisoformat(e["date"])


# ---------- provided samples ----------

@pytest.mark.parametrize("sample", [
    s for s in load("sample_calls.json") if s["tool"] in ("list_sessions", "get_progress")
])
def test_sample_calls_match(sample):
    actual = client.post(f"/tools/{sample['tool']}", json=sample["request"]).json()
    assert actual == sample["response"]