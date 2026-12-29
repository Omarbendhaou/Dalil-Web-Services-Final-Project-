"""Pydantic schemas and taxonomy constants for API publishing and moderation."""

from datetime import datetime
import re
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

DefinitionFormat = Literal["openapi", "blueprint", "raml", "wadl", "discovery", "other"]
ApiPlatform = Literal["web", "mobile", "cloud", "iot", "government", "all"]
ApiEnvironment = Literal["production", "sandbox", "both"]
AuthMethod = Literal["none", "api_key", "basic", "hmac", "oauth2"]
ApiStatus = Literal["pending", "approved", "rejected"]
ModerationDecision = Literal["approved", "rejected"]

ALLOWED_CATEGORIES: tuple[str, ...] = (
    "Payments & FinTech",
    "Government & Open Data",
    "Transport & Maps",
    "Logistics & Delivery",
    "Telecom & SMS",
    "Identity & KYC",
    "Weather & Environment",
    "Commerce & Invoices",
    "Other",
)

ALLOWED_DEFINITION_FORMATS: tuple[str, ...] = (
    "openapi",
    "blueprint",
    "raml",
    "wadl",
    "discovery",
    "other",
)

ALLOWED_PLATFORMS: tuple[str, ...] = ("web", "mobile", "cloud", "iot", "government", "all")
ALLOWED_ENVIRONMENTS: tuple[str, ...] = ("production", "sandbox", "both")
ALLOWED_AUTH_METHODS: tuple[str, ...] = ("none", "api_key", "basic", "hmac", "oauth2")
ALLOWED_LANGUAGES: tuple[str, ...] = ("en", "fr", "ar", "es", "it")


def _clean_tags(raw_tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in raw_tags:
        normalized = tag.strip().lower()
        if not normalized:
            continue
        if len(normalized) > 40:
            raise ValueError("Each tag must be at most 40 characters.")
        if normalized not in seen:
            seen.add(normalized)
            cleaned.append(normalized)
    if len(cleaned) > 15:
        raise ValueError("At most 15 tags are allowed.")
    return cleaned


def _normalize_github_repo(value: str | None) -> str | None:
    if value is None:
        return None
    if "\x00" in value:
        raise ValueError("github_repo must not contain null characters.")
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.startswith(("https://github.com/", "http://github.com/")):
        if cleaned.startswith("http://"):
            raise ValueError("github_repo URL must use https://github.com/owner/repo.")
        cleaned = cleaned.removeprefix("https://github.com/").strip("/")
        if cleaned.endswith(".git"):
            cleaned = cleaned[:-4]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", cleaned):
        raise ValueError("github_repo must be in 'owner/repo' or 'https://github.com/owner/repo' format.")
    owner, repo = cleaned.split("/", 1)
    if (
        set(owner) <= {"."}
        or set(repo) <= {"."}
        or owner.startswith(".")
        or owner.endswith(".")
    ):
        raise ValueError("github_repo owner and repository name cannot be dot-only segments.")
    return cleaned


class ApiCreateRequest(BaseModel):
    """Payload matching Section 4.1 of the Dalil brief for publishing an API."""

    name: str = Field(min_length=2, max_length=150)
    definition_url: str = Field(min_length=10, max_length=500)
    definition_format: DefinitionFormat
    is_official: bool
    logo_url: str | None = Field(default=None, max_length=500)
    category: str = Field(min_length=2, max_length=80)
    tags: list[str] = Field(default_factory=list)
    description: str = Field(min_length=150, max_length=5000)

    # Optional technical metadata defaulting cleanly when omitted on initial submit
    base_url: str | None = Field(default=None, max_length=500)
    platform: ApiPlatform = "all"
    environment: ApiEnvironment = "production"
    auth_method: AuthMethod = "none"
    github_repo: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("API name must be at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def check_description_length(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 150:
            raise ValueError("Description must be at least 150 characters.")
        return cleaned

    @field_validator("category")
    @classmethod
    def check_category(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned not in ALLOWED_CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(ALLOWED_CATEGORIES)}")
        return cleaned

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return _clean_tags(value)

    @field_validator("github_repo")
    @classmethod
    def validate_github_repo(cls, value: str | None) -> str | None:
        return _normalize_github_repo(value)


class ApiUpdateRequest(BaseModel):
    """Owner or admin partial update payload for an API entry."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    definition_url: str | None = Field(default=None, min_length=10, max_length=500)
    definition_format: DefinitionFormat | None = None
    is_official: bool | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    tags: list[str] | None = None
    description: str | None = Field(default=None, min_length=150, max_length=5000)
    base_url: str | None = Field(default=None, max_length=500)
    platform: ApiPlatform | None = None
    environment: ApiEnvironment | None = None
    auth_method: AuthMethod | None = None
    github_repo: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("API name must be at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def check_description_length(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 150:
            raise ValueError("Description must be at least 150 characters.")
        return cleaned

    @field_validator("category")
    @classmethod
    def check_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if cleaned not in ALLOWED_CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(ALLOWED_CATEGORIES)}")
        return cleaned

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_tags(value)

    @field_validator("github_repo")
    @classmethod
    def validate_github_repo(cls, value: str | None) -> str | None:
        return _normalize_github_repo(value)


class ApiModerationRequest(BaseModel):
    """Admin-only moderation payload to approve or reject an API."""

    status: ModerationDecision


class ApiPublic(BaseModel):
    """Public representation of a catalog API with HATEOAS links."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    slug: str
    description: str
    base_url: str
    definition_url: str
    definition_format: DefinitionFormat
    is_official: bool
    logo_url: str | None
    category: str
    platform: ApiPlatform
    environment: ApiEnvironment
    tags: list[str]
    auth_method: AuthMethod
    auth_passport: dict
    rest_doctor_report: dict
    status: ApiStatus
    is_verified_source: bool
    source_reference: str | None
    github_repo: str | None
    github_activity: dict
    avg_rating: float | None = None
    rating_count: int = 0
    uptime_pct: float | None = None
    avg_latency_ms: int | None = None
    check_count: int = 0
    latest_result_kind: str | None = None
    time_window: dict | None = None
    created_at: datetime
    updated_at: datetime
    links: dict[str, str] = Field(alias="_links", default_factory=dict)


class RatingCreateRequest(BaseModel):
    """Payload to submit a 1-5 rating for an approved API (one per user per API)."""

    score: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class RatingPublic(BaseModel):
    """Public representation of a user rating."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    api_id: uuid.UUID
    user_id: uuid.UUID
    score: int
    comment: str | None
    created_at: datetime
    links: dict[str, str] = Field(alias="_links", default_factory=dict)


class CheckPublic(BaseModel):
    """Public representation of a historical Proof check."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    api_id: uuid.UUID
    target_url: str
    http_method: str
    is_up: bool
    result_kind: str
    status_code: int | None
    latency_ms: int | None
    content_type: str | None
    what_tested: str
    error_message: str | None
    checked_at: datetime
    links: dict[str, str] = Field(alias="_links", default_factory=dict)
