
from fastapi import FastAPI, Request

from app.errors import ToolError
from app.store import store
from app.tools import TOOLS, Caller
from app.auth import authenticate


app = FastAPI(title="Alcovia Tool Layer")

ROLES = {"teen", "parent", "coach"}

ERROR_LEGEND = (
    "Errors: forbidden = the caller is unknown or may not act for that student; "
    "not_found = that ID or record does not exist; "
    "invalid_request = an argument is missing, malformed or breaks a rule, so read the message "
    "and explain it to the user; "
    "needs_clarification = ask the user for the missing detail, then retry."
)


def fail(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


@app.get("/tools")
def list_tools():
    return [
        {
            "name": t.name,
            "description": f"{t.description} {ERROR_LEGEND}",
            "input_schema": t.input_schema,
            "parameters": t.input_schema,
        }
        for t in TOOLS.values()
    ]


@app.post("/reset")
def reset():
    store.reset()
    return {"ok": True, "data": {"reset": True}}


@app.post("/tools/{tool_name}")
async def call_tool(tool_name: str, request: Request):
    tool = TOOLS.get(tool_name)

    if tool is None:
        return fail("not_found", f"Unknown tool '{tool_name}'. See GET /tools.")

    try:
        body = await request.json()
    except Exception:
        return fail("invalid_request", "Request body must be valid JSON.")

    if not isinstance(body, dict):
        return fail("invalid_request", "Request body must be a JSON object.")

    caller_id = body.get("caller_id")
    role = body.get("role")
    args = body.get("args", {})

    if not isinstance(caller_id, str) or not caller_id:
        return fail("invalid_request", "caller_id must be a non-empty string.")

    if role not in ROLES:
        return fail("invalid_request", "role must be one of: teen, parent, coach.")

    if not isinstance(args, dict):
        return fail("invalid_request", "args must be a JSON object.")

    try:
        caller = Caller(caller_id, role)
        authenticate(store, caller)

        data = tool.handler(store, caller, args)

        return {"ok": True, "data": data}

    except ToolError as e:
        return fail(e.code, e.message)
