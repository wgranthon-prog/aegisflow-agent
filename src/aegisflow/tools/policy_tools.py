"""Policy issuance & client memory retrieval tools with HITL enforcement."""

from __future__ import annotations

import uuid
from typing import Any

from aegisflow.memory.store import PersistentMemoryStore
from aegisflow.observability.logger import log_intent, log_outcome
from aegisflow.observability.tracing import trace_agent_step
from aegisflow.schemas import PolicyIssuanceResult, UnderwritingDecision


def issue_collective_policy(
    underwriting_decision: dict[str, Any],
    human_approved: bool = False,
) -> dict[str, Any]:
    """Issue a synthetic collective insurance policy or pause at the HITL gate.

    Args:
        underwriting_decision: Output dictionary from evaluate_collective_underwriting.
        human_approved: Explicit confirmation flag set only after human underwriter review.

    Returns:
        PolicyIssuanceResult dict with policy_id if issued, or PENDING_HITL_APPROVAL status.
    """
    with trace_agent_step("issue_collective_policy"):
        decision = UnderwritingDecision.model_validate(underwriting_decision)
        log_intent(
            "issue_collective_policy",
            "PolicyIssuanceAgent",
            {
                "company": decision.company_name,
                "requires_hitl": decision.requires_hitl,
                "human_approved": human_approved,
            },
        )

        if decision.requires_hitl and not human_approved:
            pending = PolicyIssuanceResult(
                status="PENDING_HITL_APPROVAL",
                policy_id=None,
                company_name=decision.company_name,
                final_annual_premium_usd=decision.final_annual_premium_usd,
                requires_hitl=True,
                audit_note="Execution paused at HITL gate: " + "; ".join(decision.hitl_reasons),
            )
            log_outcome("issue_collective_policy", "PolicyIssuanceAgent", "paused_for_hitl", {"reasons": decision.hitl_reasons})
            return pending.model_dump(mode="json")

        policy_id = f"AEG-2026-{uuid.uuid4().hex[:6].upper()}"
        status = "ISSUED_HITL_APPROVED" if decision.requires_hitl else "ISSUED_STP"
        result = PolicyIssuanceResult(
            status=status,
            policy_id=policy_id,
            company_name=decision.company_name,
            final_annual_premium_usd=decision.final_annual_premium_usd,
            requires_hitl=decision.requires_hitl,
            audit_note=f"Policy {policy_id} issued ({status}).",
        )
        log_outcome("issue_collective_policy", "PolicyIssuanceAgent", status, {"policy_id": policy_id})
        return result.model_dump(mode="json")


def fetch_client_underwriting_memory(company_name: str, db_path: str | None = None) -> dict[str, Any]:
    """Retrieve persisted underwriting preferences for a client across sessions.

    Args:
        company_name: Legal or commercial name of the client company.
        db_path: Optional override path to the persistent SQLite memory database.

    Returns:
        Dictionary with found flag and stored memory summary (if any).
    """
    with trace_agent_step("fetch_client_underwriting_memory"):
        store = PersistentMemoryStore(db_path=db_path)
        summary = store.get_client_memory(company_name)
        return {
            "company_name": company_name,
            "found": summary is not None,
            "memory_summary": summary or "No prior underwriting preferences recorded.",
        }
