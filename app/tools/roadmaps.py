from app.args import parse_args
from app.auth import require_student
from app.errors import ToolError
from app.tools.base import Tool


def get_roadmap(store, caller, args):
    a = parse_args(args, required=("student_id",))
    student = require_student(store, caller, a["student_id"])
    roadmap = store.roadmaps.get(student["student_id"])
    if roadmap is None:
        raise ToolError("not_found", "No roadmap has been created for this student yet.")
    return {
        "student_id": roadmap["student_id"],
        "updated_at": roadmap["updated_at"],
        "goals": [
            {
                "goal_id": g["goal_id"],
                "title": g["title"],
                "milestones": [
                    {
                        "milestone_id": m["milestone_id"],
                        "title": m["title"],
                        "status": m["status"],
                        "due_date": m["due_date"],
                    }
                    for m in g["milestones"]
                ],
            }
            for g in roadmap["goals"]
        ],
    }


TOOLS = [
    Tool(
        name="get_roadmap",
        description=(
            "Get a student's roadmap: their goals and the milestones under each goal, with "
            "status (done, in_progress, not_started) and due date. Use it for questions like "
            "'what's left on the roadmap?' or 'what is due next?'. The 'updated_at' field says "
            "when the roadmap was last edited; the progress log may be newer, so mention the "
            "date when it matters. Returns not_found if the student has no roadmap yet and "
            "forbidden if the caller may not see this student."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "Student ID such as 'ST001'. Get it from list_students.",
                }
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
        handler=get_roadmap,
    ),
]