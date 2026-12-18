from app.args import parse_args
from app.auth import accessible_student_ids
from app.tools.base import Tool


def public_student(s: dict) -> dict:
    # Explicit whitelist: phone, parent_ids and joined_on never leave the server.
    return {
        "student_id": s["student_id"],
        "name": s["name"],
        "grade": s["grade"],
        "coach_id": s["coach_id"],
        "status": s["status"],
    }


def list_students(store, caller, args):
    a = parse_args(args, optional=("name",))
    needle = " ".join(a["name"].lower().split()) if a["name"] else None
    rows = []
    for sid in sorted(accessible_student_ids(store, caller)):
        student = store.students[sid]
        if needle and needle not in student["name"].lower():
            continue
        rows.append(public_student(student))
    return {"students": rows}


TOOLS = [
    Tool(
        name="list_students",
        description=(
            "List the students the current caller is allowed to act for: a teen sees only "
            "themselves, a parent sees their own children, a coach sees their assigned students. "
            "Call this first whenever you need a student_id, for example when the user says "
            "'my son' or names a child. Optionally filter by part of the name (case-insensitive). "
            "An empty list means no matching student is accessible to this caller; "
            "do not guess an ID."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Optional. Part of the student's name, e.g. 'aarav'.",
                }
            },
            "additionalProperties": False,
        },
        handler=list_students,
    )
]