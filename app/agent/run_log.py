"""智能体运行记录：四段闭环的留痕。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Protocol


class Phase(str, Enum):
    PERCEIVE = "PERCEIVE"
    DECIDE = "DECIDE"
    ACT = "ACT"
    EVALUATE = "EVALUATE"


@dataclass
class AgentRun:
    phase: Phase
    input_snapshot: str = ""
    decision: str = ""
    score: float = 0.0
    duration_ms: int = 0
    created_at: datetime = field(default_factory=datetime.now)


class AgentRunRepository(Protocol):
    def append(self, run: AgentRun) -> None: ...

    def list_all(self) -> list[AgentRun]: ...


class InMemoryRunRepository:
    def __init__(self) -> None:
        self.runs: list[AgentRun] = []

    def append(self, run: AgentRun) -> None:
        self.runs.append(run)

    def list_all(self) -> list[AgentRun]:
        return list(self.runs)