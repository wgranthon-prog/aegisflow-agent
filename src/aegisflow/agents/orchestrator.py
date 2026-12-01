"""ADK Multi-Agent Orchestrator with Strategic Model Routing."""

from __future__ import annotations

from google.adk.agents import LlmAgent, SequentialAgent

from aegisflow.agents.prompts import (
    INTAKE_CONSTITUTION,
    ISSUANCE_CONSTITUTION,
    UNDERWRITING_CONSTITUTION,
)
from aegisflow.tools.policy_tools import (
    fetch_client_underwriting_memory,
    issue_collective_policy,
)
from aegisflow.tools.underwriting_tools import (
    evaluate_collective_underwriting,
    validate_underwriting_payload,
)

FLASH_MODEL = "gemini-2.5-flash"
PRO_MODEL = "gemini-2.5-pro"


def build_aegisflow_pipeline() -> SequentialAgent:
    """Build the 3-stage ADK SequentialAgent pipeline with Flash/Pro model routing."""
    intake_agent = LlmAgent(
        name="IntakeTriageAgent",
        model=FLASH_MODEL,
        instruction=INTAKE_CONSTITUTION,
        tools=[validate_underwriting_payload],
        output_key="validated_intake",
    )

    underwriting_agent = LlmAgent(
        name="UnderwritingRulesAgent",
        model=PRO_MODEL,
        instruction=UNDERWRITING_CONSTITUTION,
        tools=[fetch_client_underwriting_memory, evaluate_collective_underwriting],
        output_key="underwriting_decision",
    )

    issuance_agent = LlmAgent(
        name="PolicyIssuanceAgent",
        model=FLASH_MODEL,
        instruction=ISSUANCE_CONSTITUTION,
        tools=[issue_collective_policy],
        output_key="issuance_result",
    )

    return SequentialAgent(
        name="AegisFlowSTPPipeline",
        sub_agents=[intake_agent, underwriting_agent, issuance_agent],
        description="End-to-end collective insurance intake, underwriting, and HITL-gated issuance.",
    )


root_agent = build_aegisflow_pipeline()
