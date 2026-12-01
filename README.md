# AegisFlow — Autonomous Insurance Underwriting & STP Issuance Swarm

> **Disclaimer:** This is a **100% synthetic** reference implementation built for the *AI in 5 Days Assessment Agent* challenge. All company names ("Aegis Seguros", "TechAndina S.A.C."), policy IDs, and underwriting rules are fictional.

## Problem & Solution
Traditional group health/life insurance issuance relies on manual broker intake, spreadsheet validation, and slow underwriter reviews. **AegisFlow** automates Straight-Through Processing (STP) using a multi-agent Google ADK architecture with strict guardrails, PII redaction, and Human-in-the-Loop (HITL) approval gates for high-risk exceptions.

## Architecture (AgentOps Matrix Coverage)
1. **Tool & Interface Design:** Specific tool names, comprehensive docstrings, strict Pydantic I/O schemas, and guided error recovery instructions.
2. **Context & Memory:** Constitutional system instructions, token-based history compaction, persistent SQLite/Firestore session & memory store, and `asyncio` background memory consolidation.
3. **Orchestration & Logic:** ADK `SequentialAgent` + `LlmAgent` coordinator, strategic model routing (`gemini-2.5-flash` for intake/issuance, `gemini-2.5-pro` for underwriting), self-eval policy guardrails, and HITL confirmation hooks.
4. **Observability & Tracing:** Structured JSON logging (`structlog`), explicit **Intent vs. Outcome** capture, OpenTelemetry distributed spans, and active PII redaction (Cloud DLP + regex fallback).
5. **Infrastructure & CI/CD:** Automated golden-dataset evaluation suite (`pytest`), Terraform IaC (`terraform/`), and Google Cloud Secret Manager integration.

## Project Structure
```text
aegisflow-agent/
├── src/aegisflow/
│   ├── config/          # Secret Manager & environment configuration
│   ├── observability/   # Structured JSON logger, OTel tracing, PII redactor
│   ├── memory/          # Persistent store, history compactor, async worker
│   ├── tools/           # Underwriting & policy issuance tools
│   ├── agents/          # Prompts, guardrails, HITL hooks, ADK orchestrator
│   ├── schemas.py       # Strict Pydantic I/O contracts
│   └── main.py          # CLI / interactive entrypoint
├── terraform/           # IaC for Secret Manager, Firestore, Cloud Run
├── tests/evals/         # Golden dataset & automated regression suite
└── pyproject.toml
```

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
