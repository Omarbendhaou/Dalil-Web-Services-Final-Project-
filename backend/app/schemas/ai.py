"""Pydantic schemas for Step 8 AI Assistant, Goal-to-Stack, Debugger, and CKAN Search."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field, field_validator


def _strip_required(value: str, *, field_name: str, min_len: int = 2) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must be at least {min_len} non-whitespace characters.")
    return cleaned


class AiRecommendRequest(BaseModel):
    """Input for AI catalog side-panel search/recommendations."""

    query: str = Field(min_length=2, max_length=1500)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        return _strip_required(value, field_name="query", min_len=2)


class GoalToStackRequest(BaseModel):
    """Input for Goal-to-Stack architecture and starter-code generation."""

    goal: str = Field(min_length=3, max_length=2000)

    @field_validator("goal")
    @classmethod
    def validate_goal(cls, value: str) -> str:
        return _strip_required(value, field_name="goal", min_len=3)


class AskApiRequest(BaseModel):
    """Input for 'Ask about this API' grounded Q&A."""

    question: str = Field(min_length=3, max_length=1500)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        return _strip_required(value, field_name="question", min_len=3)


class DebugAnalysisRequest(BaseModel):
    """Input for the secret-redacting AI Debugging Assistant."""

    request_text: str = Field(min_length=3, max_length=2500)
    error_text: str = Field(min_length=2, max_length=2500)
    api_slug: str | None = Field(default=None, max_length=160)

    @field_validator("request_text")
    @classmethod
    def validate_request(cls, value: str) -> str:
        return _strip_required(value, field_name="request_text", min_len=3)

    @field_validator("error_text")
    @classmethod
    def validate_error(cls, value: str) -> str:
        return _strip_required(value, field_name="error_text", min_len=2)


class RecommendedApiItem(BaseModel):
    """Validated catalog-only API recommendation."""

    slug: str
    name: str
    category: str
    reason: str
    latest_result_kind: str | None = None
    uptime_pct: float | None = None
    is_verified_source: bool


class GoalStepItem(BaseModel):
    """Ordered Goal-to-Stack step grounded strictly in catalog APIs."""

    step_number: int = Field(ge=1)
    title: str
    api_slug: str
    api_name: str
    reason: str
    starter_code: str


class RecipePublic(BaseModel):
    """Serialized Goal-to-Stack recipe persisted in the recipes table."""

    id: uuid.UUID
    goal: str
    summary: str
    steps: list[GoalStepItem]
    generation_mode: Literal["gemini", "fallback"]
    fallback_reason: str | None = None
    model: str
    redacted_types: list[str] = Field(default_factory=list)
    created_at: datetime
    links: dict[str, str] = Field(alias="_links", default_factory=dict)


class LlmRecommendationsOutput(BaseModel):
    """Strict schema expected back from Gemini for recommendations."""

    summary: str = Field(min_length=5, max_length=600)
    recommendations: list[dict[str, str]] = Field(min_length=1, max_length=5)


class LlmGoalStepsOutput(BaseModel):
    """Strict schema expected back from Gemini for Goal-to-Stack."""

    summary: str = Field(min_length=5, max_length=600)
    steps: list[dict[str, str]] = Field(min_length=1, max_length=5)


class LlmAskApiOutput(BaseModel):
    """Strict schema expected back from Gemini for 'Ask about this API'."""

    answer: str = Field(min_length=5, max_length=2000)
    warnings: list[str] = Field(default_factory=list, max_length=6)


class LlmDebugOutput(BaseModel):
    """Strict schema expected back from Gemini for the Debugging Assistant."""

    summary: str = Field(min_length=5, max_length=800)
    likely_causes: list[str] = Field(min_length=1, max_length=6)
    suggested_fixes: list[str] = Field(min_length=1, max_length=6)
