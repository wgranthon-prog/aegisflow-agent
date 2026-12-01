"""Human-in-the-Loop (HITL) approval hook for high-stakes policy issuance."""

from __future__ import annotations

from typing import Any, Callable

from aegisflow.memory.store import PersistentMemoryStore
from aegisflow.observability.logger import log_intent, log_outcome


def request_human_approval(
    session_id: str,
    decision: dict[str, Any],
    store: PersistentMemoryStore,
    prompt_fn: Callable[[str], str] | None = None,
) -> bool:
    """Pause execution and require explicit human confirmation before high-stakes issuance.

    Persists the pending checkpoint to PersistentMemoryStore so the workflow can
    safely resume or audit the decision.
    """
    reasons = "; ".join(decision.get("hitl_reasons", ["Threshold exceeded"]))
    store.save_session_state(
        session_id,
        {"status": "PENDING_HITL_APPROVAL", "decision": decision},
    )
    log_intent("hitl_approval_gate", "HITLHook", {"session_id": session_id, "reasons": reasons})

    if prompt_fn is None:
        return False

    prompt_msg = (
        f"\n[HITL GATE] Policy issuance paused for {decision.get('company_name')}.\n"
        f"Reasons: {reasons}\n"
        "Type 'approve' to authorize issuance or 'reject' to decline: "
    )
    answer = prompt_fn(prompt_msg).strip().lower()
    approved = answer in {"approve", "approved", "yes", "y"}

    log_outcome(
        "hitl_approval_gate",
        "HITLHook",
        "approved" if approved else "rejected",
        {"session_id": session_id},
    )
    return approved
