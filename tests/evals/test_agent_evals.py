"""Automated regression & AgentOps rubric evaluation suite against golden_dataset.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aegisflow.agents.guardrails import evaluate_input_guardrail, evaluate_output_self_eval
from aegisflow.agents.hitl import request_human_approval
from aegisflow.memory.async_worker import AsyncMemoryConsolidator
from aegisflow.memory.compactor import compact_history
from aegisflow.memory.store import PersistentMemoryStore
from aegisflow.observability.pii_redactor import redact_pii
from aegisflow.tools.policy_tools import fetch_client_underwriting_memory, issue_collective_policy
from aegisflow.tools.underwriting_tools import (
    evaluate_collective_underwriting,
    validate_underwriting_payload,
)

GOLDEN_PATH = Path(__file__).parent / "golden_dataset.json"


def _load_golden() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", _load_golden(), ids=lambda c: c["case_id"])
def test_golden_dataset_cases(case: dict) -> None:
    """Verify deterministic underwriting, guided errors, HITL, and guardrails."""
    guard = evaluate_input_guardrail(case["raw_text"])
    if case["expected_status"] == "BLOCKED":
        assert not guard.allowed
        return
    assert guard.allowed

    intake = validate_underwriting_payload(case["payload"])
    if case["expected_status"] == "validation_error":
        assert intake["status"] == "validation_error"
        for field in case["expected_missing_fields"]:
            assert field in intake["missing_fields"]
        assert "Do NOT guess" in intake["recovery_instruction"]
        return

    assert intake["status"] == "valid"
    decision = evaluate_collective_underwriting(intake["request"])
    assert decision["requires_hitl"] is case["expected_requires_hitl"]

    issuance = issue_collective_policy(decision, human_approved=False)
    assert issuance["status"] == case["expected_status"]

    self_eval = evaluate_output_self_eval(
        str(issuance),
        requires_hitl=decision["requires_hitl"],
    )
    assert self_eval.allowed


def test_hitl_approval_resume(tmp_path: Path) -> None:
    """Verify HITL checkpoint persists and resumes only on explicit human approval."""
    store = PersistentMemoryStore(db_path=str(tmp_path / "hitl.db"))
    decision = {
        "company_name": "Constructora Pacifico",
        "plan_tier": "PLUS",
        "base_annual_premium_usd": 247000.0,
        "final_annual_premium_usd": 192660.0,
        "applied_discount_pct": 22.0,
        "stp_eligible": False,
        "requires_hitl": True,
        "hitl_reasons": ["Discount 22% exceeds 15%"],
        "decision_summary": "Escalated",
    }
    approved = request_human_approval(
        session_id="sess-hitl-1",
        decision=decision,
        store=store,
        prompt_fn=lambda _msg: "approve",
    )
    assert approved is True
    saved = store.load_session_state("sess-hitl-1")
    assert saved["status"] == "PENDING_HITL_APPROVAL"

    issuance = issue_collective_policy(decision, human_approved=approved)
    assert issuance["status"] == "ISSUED_HITL_APPROVED"
    assert issuance["policy_id"].startswith("AEG-2026-")


def test_pii_redaction_and_compaction() -> None:
    """Verify PII scrubbing and token-budget history compaction."""
    scrubbed = redact_pii("Contact alice@broker.example or DNI: AB1234567")
    assert "alice@broker.example" not in scrubbed
    assert "[EMAIL_REDACTED]" in scrubbed
    assert "[ID_REDACTED]" in scrubbed

    long_msgs = [{"role": "user", "content": "Negotiation turn " * 30} for _ in range(10)]
    compacted = compact_history(long_msgs, max_tokens=200, keep_recent_turns=3)
    assert compacted.summary_applied is True
    assert compacted.compacted_messages[0]["content"].startswith("[COMPACTED_HISTORY_SUMMARY]")


@pytest.mark.asyncio
async def test_async_memory_consolidation(tmp_path: Path) -> None:
    """Verify non-blocking background memory consolidation persists client preferences."""
    db_path = str(tmp_path / "async_mem.db")
    store = PersistentMemoryStore(db_path=db_path)
    consolidator = AsyncMemoryConsolidator(store)

    consolidator.schedule_consolidation(
        session_id="sess-mem-1",
        company_name="Clinica Horizon",
        messages=[{"role": "user", "content": "Preferencia: facturacion trimestral sin dental."}],
    )
    await consolidator.drain()

    mem = fetch_client_underwriting_memory("Clinica Horizon", db_path=db_path)
    assert mem["found"] is True
    assert "trimestral" in mem["memory_summary"]
