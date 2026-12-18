from app.tools import faqs, progress, roadmaps, sessions, students
from app.tools.base import Caller, Tool

TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        *students.TOOLS,
        *roadmaps.TOOLS,
        *sessions.TOOLS,
        *progress.TOOLS,
        *faqs.TOOLS,
    )
}

__all__ = ["TOOLS", "Caller", "Tool"]