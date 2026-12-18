from datetime import date

from app.args import parse_args
from app.auth import require_student
from app.errors import ToolError
from app.store import normalize_date
from app.tools.base import Tool


def _parse_date(key: str, value: str | None):
    if value is None:
        return None
    try:
        return date.fromisoformat(normalize_date(value))
    except ValueError:
        raise ToolError("invalid_request", f"'{key}' must be a date like 2026-12-17.")


def get_progress(store, caller, args):
    a = parse_args(args, required=("student_id",), optional=("from", "to"))
    student = require_student(store, caller, a["student_id"])
    start, end = _parse_date("from", a["from"]), _parse_date("to", a["to"])
    if start and end and start > end:
        raise ToolError("invalid_request", "'from' must not be later than 'to'.")

    rows = []
    for e in store.progress:
        if e["student_id"] != student["student_id"]:
            continue
        d = date.fromisoformat(e["date"])
        if (start and d < start) or (end and d > end):
            continue
        rows.append((d, e["log_id"], e))
    rows.sort(key=lambda r: (r[0], r[1]))

    return {
        "entries": [
            {"log_id": e["log_id"], "student_id": e["student_id"], "date": e["date"], "text": e["text"]}
            for _, _, e in rows
        ]
    }


TOOLS = [
    Tool(
        name="get_progress",
        description=(
            "Get a student's dated progress-log entries written by coaches, oldest first. "
            "Use it for 'how is X doing?' or 'what happened last month?'. Optionally limit "
            "with 'from' and 'to' (inclusive, YYYY-MM-DD). An empty list means nothing was "
            "logged in that range; it does not mean the student did nothing. Log entries can "
            "be newer than the roadmap, so if they disagree, report both with their dates "
            "rather than choosing one."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "Student ID such as 'ST001'. Get it from list_students.",
                },
                "from": {"type": "string", "description": "Optional start date, YYYY-MM-DD, inclusive."},
                "to": {"type": "string", "description": "Optional end date, YYYY-MM-DD, inclusive."},
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
        handler=get_progress,
    ),
]