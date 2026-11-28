"""Typed contracts for agent handoffs."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DoubtAnalysis(BaseModel):
    intent: str = "clarification"
    requires_content_change: bool = False
    change_request: str = ""
    target_concept: str = ""
    reason: str = "Doubt analyzed."
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class DirectorAction(BaseModel):
    action: str = "STAY"
    frame_id: Optional[int] = None
    target: str = ""
    reason: str = "Action determined."
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class ExplanationResult(BaseModel):
    explanation: str = ""
    grounded_frame_ids: List[int] = Field(default_factory=list)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
