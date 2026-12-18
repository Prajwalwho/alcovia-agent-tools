
import copy
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ACTION_LOG = ROOT / "actions_log.jsonl"


def _load(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def normalize_date(value: str) -> str:
    """'17/12/2026' (day/month/year) -> '2026-12-17'. ISO dates pass through."""
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", value.strip())
    if m:
        d, mo, y = m.groups()
        return f"{y}-{mo}-{d}"
    return value.strip()


class Store:
    """In-memory copy of the dataset. The files in data/ are never modified."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.now = datetime.fromisoformat(_load("meta.json")["now"])

        self.students = {}
        for s in copy.deepcopy(_load("students.json")):
            s["name"] = " ".join(s["name"].split()).title()
            self.students[s["student_id"]] = s

        self.parents = {p["parent_id"]: p for p in _load("parents.json")}
        self.coaches = {c["coach_id"]: c for c in _load("coaches.json")}
        self.roadmaps = {r["student_id"]: r for r in _load("roadmaps.json")}

        # keyed by session_id, so the duplicate S057 collapses to one record
        self.sessions = {s["session_id"]: s for s in _load("sessions.json")}

        self.progress = []
        for e in _load("progress_logs.json"):
            e["student_id"] = e["student_id"].strip().upper()
            e["date"] = normalize_date(e["date"])
            self.progress.append(e)

        self.faqs = _load("faqs.json")
        self.tasks = []
        self.feedback = []
        self.reschedules = []

        ACTION_LOG.write_text("", encoding="utf-8")

    def log_action(self, tool: str, caller_id: str, role: str, args: dict, result: dict):
        record = {
            "at": self.now.isoformat(),
            "tool": tool,
            "caller_id": caller_id,
            "role": role,
            "args": args,
            "result": result,
        }
        with ACTION_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")


store = Store()
