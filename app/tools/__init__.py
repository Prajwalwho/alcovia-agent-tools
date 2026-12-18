from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Caller:
    id: str
    role: str


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict
    handler: Callable  # handler(store, caller, args) -> dict


TOOLS: dict[str, Tool] = {}