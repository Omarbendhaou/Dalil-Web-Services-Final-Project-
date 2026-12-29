"""Pydantic schemas for the Missing-API demand board (search_requests)."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SearchRequestCreate(BaseModel):
    """Payload to record a zero-result search or submit a missing-API request."""

    query_text: str = Field(min_length=2, max_length=200)

    @field_validator("query_text")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        collapsed = " ".join(value.split()).strip()
        if len(collapsed) < 2:
            raise ValueError("query_text must contain at least 2 non-whitespace characters.")
        return collapsed


class SearchRequestAdminUpdate(BaseModel):
    """Admin-only payload to mark a missing-API request open or fulfilled."""

    status: Literal["open", "fulfilled"]
    fulfilled_api_slug: str | None = Field(default=None, max_length=160)


class SearchRequestPublic(BaseModel):
    """Serialized Missing-API request entry with vote count and HATEOAS links."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    query_text: str
    votes: int
    status: Literal["open", "fulfilled"]
    fulfilled_api_id: uuid.UUID | None
    fulfilled_api_slug: str | None = None
    fulfilled_api_name: str | None = None
    user_has_voted: bool = False
    created_at: datetime
    links: dict[str, str] = Field(alias="_links", default_factory=dict)
