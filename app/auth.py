from app.errors import ToolError


def normalize_id(value: str) -> str:
    return value.strip().upper()


def authenticate(store, caller) -> None:
    """Reject callers who do not exist for the role they claim."""
    registry = {
        "teen": store.students,
        "parent": store.parents,
        "coach": store.coaches,
    }[caller.role]
    if caller.id not in registry:
        raise ToolError("forbidden", f"caller_id is not a known {caller.role}.")


def accessible_student_ids(store, caller) -> set[str]:
    """The ONLY place that decides which students a caller may act for."""
    if caller.role == "teen":
        return {caller.id}
    if caller.role == "parent":
        return {sid for sid, s in store.students.items() if caller.id in s["parent_ids"]}
    return {sid for sid, s in store.students.items() if s["coach_id"] == caller.id}


def require_student(store, caller, raw_student_id: str) -> dict:
    """Return the student record, or raise not_found / forbidden."""
    sid = normalize_id(raw_student_id)
    student = store.students.get(sid)
    if student is None:
        raise ToolError("not_found", f"No student with id '{sid}'.")
    if sid not in accessible_student_ids(store, caller):
        raise ToolError("forbidden", "You are not allowed to access this student.")
    return student