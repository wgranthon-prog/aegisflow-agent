"""CLI entrypoint demonstrating end-to-end orchestration, HITL, and async memory."""

from __future__ import annotations

import asyncio
from typing import Any

from aegisflow.agents.guardrails import evaluate_input_guardrail, evaluate_output_self_eval
from aegisflow.agents.hitl import request_human_approval
from aegisflow.memory.async_worker import AsyncMemoryConsolidator
from aegisflow.memory.store import PersistentMemoryStore
from aegisflow.observability.logger import logger
from aegisflow.observability.tracing import trace_agent_step
from aegisflow.tools.policy_tools import issue_collective_policy
from aegisflow.tools.underwriting_tools import (
    evaluate_collective_underwriting,
    validate_underwriting_payload,
)


async def run_deterministic_demo(
    session_id: str,
    raw_text: str,
    structured_payload: dict[str, Any],
    interactive_hitl: bool = True,
) -> dict[str, Any]:
    """Run an end-to-end synthetic underwriting flow with guardrails, HITL, and async memory."""
    store = PersistentMemoryStore()
    consolidator = AsyncMemoryConsolidator(store)

    with trace_agent_step("aegisflow_e2e_request", {"session_id": session_id}):
        guardrail = evaluate_input_guardrail(raw_text)
        if not guardrail.allowed:
            return {"status": "BLOCKED", "reason": guardrail.reason}

        intake = validate_underwriting_payload(structured_payload)
        if intake.get("status") != "valid":
            return intake

        decision = evaluate_collective_underwriting(intake["request"])
        human_approved = False
        if decision["requires_hitl"] and interactive_hitl:
            human_approved = request_human_approval(
                session_id=session_id,
                decision=decision,
                store=store,
                prompt_fn=input,
            )

        issuance = issue_collective_policy(decision, human_approved=human_approved)
        self_eval = evaluate_output_self_eval(
            str(issuance),
            requires_hitl=decision["requires_hitl"] and not human_approved,
        )
        if not self_eval.allowed:
            return {"status": "BLOCKED_BY_SELF_EVAL", "reason": self_eval.reason}

        consolidator.schedule_consolidation(
            session_id=session_id,
            company_name=intake["request"]["company_name"],
            messages=[
                {"role": "user", "content": guardrail.sanitized_text},
                {"role": "assistant", "content": issuance["audit_note"]},
            ],
        )
        await consolidator.drain()
        logger.info("e2e_flow_completed", session_id=session_id, status=issuance["status"])
        return issuance


if __name__ == "__main__":
    sample_payload = {
        "company_name": "TechAndina S.A.C.",
        "tax_id": "20999888777",
        "plan_tier": "ESENCIAL",
        "employee_count": 45,
        "avg_age": 32.0,
        "risk_category": "STANDARD",
        "requested_discount_pct": 5.0,
    }
    output = asyncio.run(
        run_deterministic_demo(
            session_id="demo-stp-001",
            raw_text="Emitir Salud Colectiva para TechAndina S.A.C. contacto juan@techandina.example",
            structured_payload=sample_payload,
            interactive_hitl=False,
        )
    )
    logger.info("cli_result", output=output)
