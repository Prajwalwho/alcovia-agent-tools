from app.tools.base import Caller, Tool
from app.tools.roadmaps import TOOLS as _ROADMAP_TOOLS
from app.tools.students import TOOLS as _STUDENT_TOOLS

TOOLS: dict[str, Tool] = {t.name: t for t in (*_STUDENT_TOOLS, *_ROADMAP_TOOLS)}

__all__ = ["TOOLS", "Caller", "Tool"]