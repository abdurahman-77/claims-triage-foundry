"""Domain models: the flat claims schema and triage outputs."""

from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Claim(BaseModel):
    """Flat claims schema. Mirrors schemas/claim.schema.json."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(pattern=r"^CLM-[0-9]{6,}$", examples=["CLM-000123"])
    policy_number: str = Field(pattern=r"^POL-[A-Z0-9]{6,}$", examples=["POL-UK12345"])
    incident_date: date
    description: str = Field(min_length=10, max_length=5000)
    estimate_gbp: float = Field(gt=0, le=10_000_000)

    @field_validator("incident_date")
    @classmethod
    def not_in_future(cls, v: date) -> date:
        if v > datetime.now(UTC).date():
            raise ValueError("incident_date cannot be in the future")
        return v


class Decision(StrEnum):
    APPROVE = "approve"
    REFER = "refer"  # route to a human handler
    REJECT = "reject"


class CoordinatorVerdict(BaseModel):
    """The JSON the coordinator agent must emit as its final message."""

    decision: Decision
    rationale: str
    fraud_score: float | None = Field(default=None, ge=0, le=1)
    approved_estimate_gbp: float | None = Field(default=None, ge=0)
    policy_valid: bool | None = None


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class ClaimStatus(StrEnum):
    RECEIVED = "received"
    IN_PROGRESS = "in_progress"
    DECIDED = "decided"
    FAILED = "failed"


class TriageResult(BaseModel):
    claim_id: str
    decision: Decision
    rationale: str
    fraud_score: float | None = None
    approved_estimate_gbp: float | None = None
    policy_valid: bool | None = None
    guardrails_applied: list[str] = Field(default_factory=list)
    usage: TokenUsage = Field(default_factory=TokenUsage)
