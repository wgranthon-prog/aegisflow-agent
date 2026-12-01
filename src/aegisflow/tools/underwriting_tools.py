"""Underwriting tools with strict schemas, guided error handling, and OTel tracing."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from aegisflow.observability.logger import log_intent, log_outcome
from aegisflow.observability.tracing import trace_agent_step
from aegisflow.schemas import (
    PlanTier,
    QuoteIntakeRequest,
    RiskCategory,
    ToolErrorResponse,
    UnderwritingDecision,
)

_BASE_RATE_PER_EMPLOYEE_USD: dict[PlanTier, float] = {
    PlanTier.ESENCIAL: 600.0,
    PlanTier.PLUS: 950.0,
    PlanTier.PLATINUM: 1400.0,
}

_STP_MAX_DISCOUNT_PCT = 15.0
_STP_MAX_PREMIUM_USD = 50_000.0


def validate_underwriting_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate raw broker intake payload against the strict QuoteIntakeRequest schema.

    Args:
        payload: Dictionary containing company_name, tax_id, plan_tier,
            employee_count, avg_age, risk_category, requested_discount_pct,
            billing_frequency, and exclude_dental.

    Returns:
        Validated QuoteIntakeRequest dict on success, or a ToolErrorResponse dict
        with explicit missing_fields and recovery_instruction for the LLM.
    """
    with trace_agent_step("validate_underwriting_payload"):
        log_intent("validate_underwriting_payload", "IntakeTriageAgent", {"keys": list(payload.keys())})
        try:
            validated = QuoteIntakeRequest.model_validate(payload)
            result = {"status": "valid", "request": validated.model_dump(mode="json")}
            log_outcome("validate_underwriting_payload", "IntakeTriageAgent", "valid", {"plan": validated.plan_tier.value})
            return result
        except ValidationError as exc:
            missing = [str(err["loc"][0]) for err in exc.errors() if err["loc"]]
            err_resp = ToolErrorResponse(
                status="validation_error",
                error_code="INVALID_INTAKE_PAYLOAD",
                message="Broker intake payload is missing required fields or has out-of-range values.",
                missing_fields=missing,
                recovery_instruction=(
                    f"Do NOT guess missing values. Ask the broker specifically for: {', '.join(missing)}. "
                    "Once provided, call validate_underwriting_payload again."
                ),
            )
            log_outcome("validate_underwriting_payload", "IntakeTriageAgent", "validation_error", {"missing": missing})
            return err_resp.model_dump(mode="json")


def evaluate_collective_underwriting(request_data: dict[str, Any]) -> dict[str, Any]:
    """Evaluate group health underwriting rules, calculate premium, and flag HITL triggers.

    Args:
        request_data: Validated dictionary matching QuoteIntakeRequest.

    Returns:
        UnderwritingDecision dict containing base/final annual premium, STP eligibility,
        and whether Human-in-the-Loop (HITL) approval is required.
    """
    with trace_agent_step("evaluate_collective_underwriting"):
        log_intent(
            "evaluate_collective_underwriting",
            "UnderwritingRulesAgent",
            {"company": request_data.get("company_name", "unknown")},
        )
        try:
            req = QuoteIntakeRequest.model_validate(request_data)
        except ValidationError as exc:
            return ToolErrorResponse(
                status="validation_error",
                error_code="UNDERWRITING_INPUT_INVALID",
                message=str(exc),
                recovery_instruction="Run validate_underwriting_payload first to obtain a valid request.",
            ).model_dump(mode="json")

        base_rate = _BASE_RATE_PER_EMPLOYEE_USD[req.plan_tier]
        age_factor = 1.0 + max(0.0, (req.avg_age - 35.0) * 0.02)
        risk_factor = {
            RiskCategory.LOW: 0.92,
            RiskCategory.STANDARD: 1.0,
            RiskCategory.HIGH: 1.30,
        }[req.risk_category]
        dental_factor = 0.93 if req.exclude_dental else 1.0

        gross_premium = round(req.employee_count * base_rate * age_factor * risk_factor * dental_factor, 2)
        final_premium = round(gross_premium * (1.0 - req.requested_discount_pct / 100.0), 2)

        hitl_reasons: list[str] = []
        if req.requested_discount_pct > _STP_MAX_DISCOUNT_PCT:
            hitl_reasons.append(
                f"Requested discount {req.requested_discount_pct}% exceeds STP limit ({_STP_MAX_DISCOUNT_PCT}%)."
            )
        if final_premium > _STP_MAX_PREMIUM_USD:
            hitl_reasons.append(
                f"Final annual premium ${final_premium:,.2f} exceeds STP limit (${_STP_MAX_PREMIUM_USD:,.2f})."
            )
        if req.risk_category == RiskCategory.HIGH and req.employee_count >= 100:
            hitl_reasons.append("Large HIGH-risk group (>=100 employees) requires senior underwriter sign-off.")

        requires_hitl = len(hitl_reasons) > 0
        decision = UnderwritingDecision(
            company_name=req.company_name,
            plan_tier=req.plan_tier,
            base_annual_premium_usd=gross_premium,
            final_annual_premium_usd=final_premium,
            applied_discount_pct=req.requested_discount_pct,
            stp_eligible=not requires_hitl,
            requires_hitl=requires_hitl,
            hitl_reasons=hitl_reasons,
            decision_summary=(
                "STP eligible for instant issuance."
                if not requires_hitl
                else "Escalated to HITL approval gate: " + "; ".join(hitl_reasons)
            ),
        )
        log_outcome(
            "evaluate_collective_underwriting",
            "UnderwritingRulesAgent",
            "hitl_required" if requires_hitl else "stp_approved",
            {"final_premium_usd": final_premium, "stp_eligible": decision.stp_eligible},
        )
        return decision.model_dump(mode="json")
