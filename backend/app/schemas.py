from typing import Literal

from pydantic import BaseModel, Field


SituationType = Literal["suspicious", "victimized"]
RiskLevel = Literal["urgent", "caution", "unclear"]


class AnalyzeRequest(BaseModel):
    situation: SituationType
    answers: dict[str, str] = Field(default_factory=dict)
    has_attachment: bool = False


class Signal(BaseModel):
    title: str
    description: str


class SimilarCase(BaseModel):
    title: str
    description: str


class Action(BaseModel):
    title: str
    description: str
    priority: Literal["now", "next", "check"]


class AnalyzeResponse(BaseModel):
    risk_level: RiskLevel
    summary: str
    signals: list[Signal]
    similar_cases: list[SimilarCase]
    actions: list[Action]
    disclaimer: str
