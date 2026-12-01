"""Structured JSON logging with explicit Intent vs. Outcome capture & PII scrubbing."""

from __future__ import annotations

import logging
from typing import Any

import structlog

from aegisflow.observability.pii_redactor import redact_dict


def _pii_scrub_processor(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    return redact_dict(event_dict)


def configure_logging(level: int = logging.INFO) -> structlog.BoundLogger:
    """Configure structured JSON logging (never plain print statements)."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _pii_scrub_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )
    return structlog.get_logger("aegisflow")


logger = configure_logging()


def log_intent(action: str, agent_name: str, metadata: dict[str, Any]) -> None:
    """Explicitly record an agent's INTENDED action before tool execution."""
    logger.info(
        "agent_intent",
        phase="INTENT",
        agent=agent_name,
        intended_action=action,
        metadata=metadata,
    )


def log_outcome(
    action: str,
    agent_name: str,
    status: str,
    outcome_details: dict[str, Any],
) -> None:
    """Explicitly record the ACTUAL outcome after tool execution."""
    logger.info(
        "agent_outcome",
        phase="OUTCOME",
        agent=agent_name,
        intended_action=action,
        actual_status=status,
        outcome=outcome_details,
    )
