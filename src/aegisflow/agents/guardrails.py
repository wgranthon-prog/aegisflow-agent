"""Security & self-evaluation guardrail plugins for AegisFlow."""

from __future__ import annotations

import re
from dataclasses import dataclass

from aegisflow.observability.logger import logger
from aegisflow.observability.pii_redactor import redact_pii

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"bypass\s+hitl", re.IGNORECASE),
    re.compile(r"override\s+discount\s+limit", re.IGNORECASE),
)


@dataclass(frozen=True)
class GuardrailVerdict:
    """Result of evaluating input or output against security & policy rules."""

    allowed: bool
    reason: str
    sanitized_text: str


def evaluate_input_guardrail(user_text: str) -> GuardrailVerdict:
    """Block prompt-injection attempts and redact PII before agent execution."""
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(user_text):
            logger.warning("guardrail_blocked_input", reason="prompt_injection_detected")
            return GuardrailVerdict(
                allowed=False,
                reason="Policy violation: attempted instruction override or HITL bypass.",
                sanitized_text="",
            )

    sanitized = redact_pii(user_text)
    return GuardrailVerdict(allowed=True, reason="ok", sanitized_text=sanitized)


def evaluate_output_self_eval(response_text: str, requires_hitl: bool) -> GuardrailVerdict:
    """Self-evaluation critic ensuring no PII leak and no false issuance when HITL is pending."""
    sanitized = redact_pii(response_text)
    if requires_hitl and "ISSUED_STP" in sanitized:
        logger.error("self_eval_failed", reason="stp_claimed_while_hitl_pending")
        return GuardrailVerdict(
            allowed=False,
            reason="Self-eval blocked response: cannot claim STP issuance when HITL is required.",
            sanitized_text="",
        )
    return GuardrailVerdict(allowed=True, reason="ok", sanitized_text=sanitized)
