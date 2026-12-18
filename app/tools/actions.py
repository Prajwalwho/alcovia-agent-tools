from datetime import datetime

from app.args import parse_args
from app.auth import normalize_id, require_student
from app.errors import ToolError
from app.policy import check_reschedule
from app.timeutil import parse_dt, to_ist_iso
from app.tools.base import Tool
from app.tools.sessions import public_session

MAX_REASON_LEN = 100
MAX_SUMMARY_LEN = 1000
MAX_FEEDBACK_LEN = 2000


def _parse_requested(value: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ToolError(
            "invalid_request",
            "'new_datetime' must be an ISO 8601 date-time such as 2026-12-28T17:30:00+05:30.",
        )
    if dt.tzinfo is None:
        raise ToolError(
            "needs_clarification",
            "The new time needs both a clock time and a timezone. Ask the user to confirm "
            "the exact time (Alcovia uses IST, +05:30), then retry.",
        )
    return dt


def reschedule_session(store, caller, args):
    a = parse_args(args, required=("session_id", "new_datetime"))
    session_id = normalize_id(a["session_id"])
    session = store.sessions.get(session_id)
    if session is None:
        raise ToolError("not_found", f"No session with id '{session_id}'.")
    student = require_student(store, caller, session["student_id"])  # access before anything else
    new_start = _parse_requested(a["new_datetime"])
    check_reschedule(store, student, session, new_start)

    old_start = to_ist_iso(parse_dt(session["start"]))
    session["start"] = to_ist_iso(new_start)
    store.reschedules.append({
        "student_id": student["student_id"],
        "session_id": session_id,
        "month": (store.now.year, store.now.month),
    })
    store.log_action(
        "reschedule_session", caller.id, caller.role,
        {"session_id": session_id, "new_datetime": session["start"]},
        {"old_start": old_start, "new_start": session["start"]},
    )
    return {"session": public_session(session, store.now)}


def escalate_to_coach(store, caller, args):
    a = parse_args(args, required=("student_id", "reason", "summary"))
    student = require_student(store, caller, a["student_id"])
    if len(a["reason"]) > MAX_REASON_LEN:
        raise ToolError("invalid_request", f"'reason' must be at most {MAX_REASON_LEN} characters.")
    if len(a["summary"]) > MAX_SUMMARY_LEN:
        raise ToolError("invalid_request", f"'summary' must be at most {MAX_SUMMARY_LEN} characters.")

    task = {
        "task_id": f"T-{len(store.tasks) + 1:04d}",
        "student_id": student["student_id"],
        "coach_id": student["coach_id"],
        "reason": a["reason"],
    }
    store.tasks.append({**task, "summary": a["summary"], "created_by": caller.id})
    store.log_action(
        "escalate_to_coach", caller.id, caller.role,
        {"student_id": student["student_id"], "reason": a["reason"], "summary": a["summary"]}, task,
    )
    return {"task": task}


def log_feedback(store, caller, args):
    a = parse_args(args, required=("student_id", "text"))
    student = require_student(store, caller, a["student_id"])
    if len(a["text"]) > MAX_FEEDBACK_LEN:
        raise ToolError("invalid_request", f"'text' must be at most {MAX_FEEDBACK_LEN} characters.")

    feedback = {"feedback_id": f"FB-{len(store.feedback) + 1:04d}", "student_id": student["student_id"]}
    store.feedback.append({**feedback, "text": a["text"], "created_by": caller.id})
    store.log_action(
        "log_feedback", caller.id, caller.role,
        {"student_id": student["student_id"], "text": a["text"]}, feedback,
    )
    return {"feedback": feedback}


TOOLS = [
    Tool(
        name="reschedule_session",
        description=(
            "Move one upcoming mentor session to a new time. This CHANGES a real family's "
            "calendar: only call it after the user has clearly confirmed the exact new date "
            "and time. Get the session_id from list_sessions (status='upcoming'). Rules: the "
            "session must be scheduled and at least 12 hours away; the new time must be at "
            "least 12 hours from now, must not fall in the winter break (30 Dec to 3 Jan) and "
            "must not clash with the mentor or the student's other sessions; each student can "
            "move at most 3 sessions a month. new_datetime must be ISO 8601 with a timezone, "
            "e.g. '2026-12-28T17:30:00+05:30' (Alcovia uses IST). Errors: needs_clarification "
            "= the time lacks a clock time or timezone, ask the user; invalid_request = a rule "
            "above blocks it, read the message and tell the user why, do not retry with "
            "tricks; forbidden = the caller may not act for this student; not_found = unknown "
            "session_id. On success the returned session shows the new start time."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "session_id": {"type": "string", "description": "Session ID such as 'S005', from list_sessions."},
                "new_datetime": {
                    "type": "string",
                    "description": "New start as ISO 8601 with timezone offset, e.g. 2026-12-28T17:30:00+05:30.",
                },
            },
            "required": ["session_id", "new_datetime"],
            "additionalProperties": False,
        },
        handler=reschedule_session,
    ),
    Tool(
        name="escalate_to_coach",
        description=(
            "Create a task for the student's coach when the request needs a human decision "
            "that you cannot make or that no other tool can do: changing a mentor, a schedule "
            "problem that reschedule_session cannot solve, a complaint, a payment or pause "
            "request, a worry about the student. Do not use it for things other tools can do "
            "or for plain feedback (use log_feedback). Pass a short 'reason' label such as "
            "'mentor_change', 'schedule_problem', 'complaint', 'payment_question' or 'other', "
            "and a self-contained 'summary' the coach can act on without seeing this chat: "
            "who asked, what they want, and any constraints. Tell the user the coach will "
            "follow up; do not promise an outcome. Returns the task_id and the coach_id."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "student_id": {"type": "string", "description": "Student ID such as 'ST009', from list_students."},
                "reason": {"type": "string", "description": "Short label, e.g. 'mentor_change'. Max 100 characters."},
                "summary": {"type": "string", "description": "Self-contained description for the coach. Max 1000 characters."},
            },
            "required": ["student_id", "reason", "summary"],
            "additionalProperties": False,
        },
        handler=escalate_to_coach,
    ),
    Tool(
        name="log_feedback",
        description=(
            "Record feedback, a compliment or a complaint about the programme, a workshop or "
            "a mentor, exactly as the user expressed it, so the team can review it later. "
            "Nobody is notified and nothing is acted on: if the user wants something done "
            "(change mentor, fix a problem), use escalate_to_coach instead, or in addition. "
            "Only log what the user actually said; do not add your own interpretation."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "student_id": {"type": "string", "description": "Student ID the feedback is about, from list_students."},
                "text": {"type": "string", "description": "The feedback in the user's own words. Max 2000 characters."},
            },
            "required": ["student_id", "text"],
            "additionalProperties": False,
        },
        handler=log_feedback,
    ),
]