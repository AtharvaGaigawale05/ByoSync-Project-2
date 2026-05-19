from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


Decision = Literal["pass", "fail", "inconclusive"]


class ActivityEvent(BaseModel):
    event_id: str
    user_id: str
    module: str
    action: str
    purpose: str
    result: Decision
    score: float
    timestamp: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class StandardResponse(BaseModel):
    module: str
    score: float
    decision: Decision
    confidence: float
    metadata: dict[str, Any] = Field(default_factory=dict)
    activity_event: ActivityEvent
    latency_ms: int


class HealthResponse(BaseModel):
    status: str
    module: str
    version: str


class VersionResponse(BaseModel):
    module: str
    version: str
    api: str
    model_names: list[str]
    supported_actions: list[str]


class StartChallengeRequest(BaseModel):
    user_id: str = Field(default="demo_user", min_length=1)
    purpose: str = Field(default="learning_demo", min_length=1)
    sequence_length: int = Field(default=3, ge=2, le=3)


class DetectedAction(BaseModel):
    action: str
    timestamp_ms: int
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: dict[str, float | int | str] = Field(default_factory=dict)


class SequenceVerification(BaseModel):
    score: float
    decision: Decision
    confidence: float
    matched_actions: list[DetectedAction]
    failure_reason: str | None = None
    suspicious_speed: bool = False
