"""Versionable data contracts for incoming tickets and triage decisions."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Category(StrEnum):
    BILLING = "billing"
    ACCESS = "access"
    TECHNICAL = "technical"
    SECURITY = "security"
    GENERAL = "general"
    UNKNOWN = "unknown"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Queue(StrEnum):
    BILLING = "billing-operations"
    ACCESS = "account-support"
    TECHNICAL = "technical-support"
    SECURITY = "security-response"
    GENERAL = "customer-support"
    REVIEW = "human-review"


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    body: Body

    @field_validator("title", "body")
    @classmethod
    def valid_unicode(cls, value: str) -> str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("text must contain valid Unicode") from None
        return value


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, revalidate_instances="always")

    category: Category
    priority: Priority
    summary: Summary
    confidence: float = Field(strict=True, ge=0, le=1, allow_inf_nan=False)

    @field_validator("summary")
    @classmethod
    def valid_summary_unicode(cls, value: str) -> str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("summary must contain valid Unicode") from None
        return value


class Routed(BaseModel):
    decision: Literal["routed"] = "routed"
    queue: Queue
    assessment: Assessment


class Review(BaseModel):
    decision: Literal["review"] = "review"
    queue: Literal[Queue.REVIEW] = Queue.REVIEW
    reason: Literal["unknown_intent", "low_confidence", "provider_failure", "invalid_assessment"]
    assessment: Assessment | None = None


Decision = Routed | Review
