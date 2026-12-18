from datetime import timedelta

from app.errors import ToolError
from app.timeutil import IST, parse_dt

# Numbers below come from the newest FAQ entries (F017, F016).
NOTICE = timedelta(hours=12)
MAX_RESCHEDULES_PER_MONTH = 3


def in_winter_break(dt) -> bool:
    """No sessions from 30 December to 3 January (inclusive), judged in IST."""
    d = dt.astimezone(IST)
    return (d.month == 12 and d.day >= 30) or (d.month == 1 and d.day <= 3)


def _overlap(start_a, minutes_a, start_b, minutes_b) -> bool:
    return start_a < start_b + timedelta(minutes=minutes_b) and start_b < start_a + timedelta(minutes=minutes_a)


def check_reschedule(store, student, session, new_start) -> None:
    """Raise ToolError('invalid_request', ...) unless moving this session is allowed."""
    now = store.now
    current = parse_dt(session["start"])

    if student["status"] != "active":
        raise ToolError("invalid_request", "This student's programme is paused, so sessions cannot be moved.")
    if session["status"] != "scheduled":
        raise ToolError("invalid_request", f"Only scheduled sessions can be moved; this session is {session['status']}.")
    if current <= now:
        raise ToolError("invalid_request", "This session's time has already passed, so it cannot be moved.")
    if current - now < NOTICE:
        raise ToolError("invalid_request", "Sessions need at least 12 hours' notice to be rescheduled.")
    if new_start == current:
        raise ToolError("invalid_request", "The session is already scheduled for that time.")
    if new_start - now < NOTICE:
        raise ToolError("invalid_request", "The new time must be at least 12 hours from now.")
    if in_winter_break(new_start):
        raise ToolError("invalid_request", "There are no sessions during the winter break (30 December to 3 January).")

    used = sum(
        1 for r in store.reschedules
        if r["student_id"] == student["student_id"] and r["month"] == (now.year, now.month)
    )
    if used >= MAX_RESCHEDULES_PER_MONTH:
        raise ToolError(
            "invalid_request",
            f"The monthly reschedule limit ({MAX_RESCHEDULES_PER_MONTH} per student) has been reached.",
        )

    for other in store.sessions.values():
        if other["session_id"] == session["session_id"] or other["status"] != "scheduled":
            continue
        other_start = parse_dt(other["start"])
        if other_start <= now:
            continue
        if not _overlap(new_start, session["duration_min"], other_start, other["duration_min"]):
            continue
        if other["mentor_id"] == session["mentor_id"]:
            raise ToolError("invalid_request", "The mentor is not available at that time.")
        if other["student_id"] == session["student_id"]:
            raise ToolError("invalid_request", "The student already has another session at that time.")