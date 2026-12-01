"""Strict Pydantic I/O schemas constraining LLM tool inputs and outputs."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class PlanTier(str, Enum):
    """Supported synthetic group health insurance plan tiers."""

    ESENCIAL = "ESENCIAL"
    PLUS = "PLUS"
    PLATINUM = "PLATINUM"


class RiskCategory(str, Enum):
    """Industry risk classification for collective underwriting."""

    LOW = "LOW"
    STANDARD = "STANDARD"
    HIGH = "HIGH"


class QuoteIntakeRequest(BaseModel):
    """Strict input schema for validating a collective policy quote/issuance request."""

    company_name: str = Field(..., min_length=2, description="Legal name of the client company.")
    tax_id: str = Field(..., min_length=8, max_length=20, description="Company Tax ID / RUC.")
    plan_tier: PlanTier = Field(..., description="Requested coverage plan tier.")
    employee_count: int = Field(..., ge=5, le=50000, description="Total insured employees.")
    avg_age: float = Field(..., ge=18.0, le=75.0, description="Average age of the employee group.")
    risk_category: RiskCategory = Field(
        default=RiskCategory.STANDARD,
        description="Industry risk classification.",
    )
    requested_discount_pct: float = Field(
        default=0.0,
        ge=0.0,
        le=50.0,
        description="Commercial discount percentage requested by the broker (0-50%).",
    )
    billing_frequency: Literal["MONTHLY", "QUARTERLY", "ANNUAL"] = Field(
        default="ANNUAL",
        description="Preferred billing cycle.",
    )
    exclude_dental: bool = Field(
        default=False,
        description="Whether dental rider is excluded per broker negotiation.",
    )


class ToolErrorResponse(BaseModel):
    """Guided error response returning actionable recovery instructions to the LLM."""

    status: Literal["validation_error", "business_rule_error", "hitl_required"]
    error_code: str
    message: str
    missing_fields: list[str] = Field(default_factory=list)
    recovery_instruction: str


class UnderwritingDecision(BaseModel):
    """Structured output from the underwriting engine."""

    company_name: str
    plan_tier: PlanTier
    base_annual_premium_usd: float
    final_annual_premium_usd: float
    applied_discount_pct: float
    stp_eligible: bool
    requires_hitl: bool
    hitl_reasons: list[str] = Field(default_factory=list)
    decision_summary: str


class PolicyIssuanceResult(BaseModel):
    """Structured output returned after policy issuance or HITL suspension."""

    status: Literal["ISSUED_STP", "ISSUED_HITL_APPROVED", "PENDING_HITL_APPROVAL", "REJECTED"]
    policy_id: str | None = None
    company_name: str
    final_annual_premium_usd: float
    requires_hitl: bool
    audit_note: str
