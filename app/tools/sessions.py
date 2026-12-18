from app.args import parse_args
from app.auth import require_student
from app.errors import ToolError
from app.timeutil import parse_dt, to_ist_iso
from app.tools.base import Tool


def public_session(s: dict, now) -> dict:
    # Explicit whitelist: internal_note and mentor_id never leave the server.
    start = parse_dt(s["start"])
    out = {
        "session_id": s["session_id"],
        "student_id": s["student_id"],
        "type": s["type"],
        "mentor_name": s["mentor_name"],
        "start": to_ist_iso(start),
        "duration_min": s["duration_min"],
        "status": s["status"],
                "summary": s.get("summary_for_family") or None,  # "" in the raw data means "no summary yet"
    }
    if s["status"] == "scheduled" and start <= now:
        out["status_note"] = (
            "The scheduled time has passed but the outcome was never recorded. "
            "Do not assume this session took place."
        )
    return out


def list_sessions(store, caller, args):
    a = parse_args(args, required=("student_id",), optional=("status",))
    student = require_student(store, caller, a["student_id"])

    status = a["status"].lower() if a["status"] else None
    if status not in (None, "upcoming", "past"):
        raise ToolError("invalid_request", "'status' must be 'upcoming', 'past', or omitted.")

    rows = []
    for s in store.sessions.values():
        if s["student_id"] != student["student_id"]:
            continue
        start = parse_dt(s["start"])
        if status == "upcoming" and not (s["status"] == "scheduled" and start > store.now):
            continue
        if status == "past" and not (start <= store.now and s["status"] != "cancelled"):
            continue
        rows.append((start, s["session_id"], s))

    rows.sort(key=lambda r: (r[0], r[1]))
    return {"sessions": [public_session(s, store.now) for _, _, s in rows]}


TOOLS = [
    Tool(
        name="list_sessions",
        description=(
            "List a student's mentor sessions, earliest first. Use status='upcoming' for "
            "'when is the next session?' (the first item is the next one) and status='past' "
            "for what already happened. Omit status to see everything, including cancelled "
            "sessions. 'summary' is the family-friendly note for finished sessions and null "
            "otherwise. If an item has 'status_note', its time has passed but the outcome is "
            "unknown: say so instead of claiming it happened. Times are IST (+05:30). "
            "To move a session use reschedule_session with the session_id from this list."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "Student ID such as 'ST001'. Get it from list_students.",
                },
                "status": {
                    "type": "string",
                    "enum": ["upcoming", "past"],
                    "description": "Optional filter. Omit to list all sessions.",
                },
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
        handler=list_sessions,
    )
]