"""Active PII redaction pipeline using Cloud DLP with deterministic local fallback."""

from __future__ import annotations

import os
import re
from typing import Any

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?){2,3}\d{3,4}\b")
_NATIONAL_ID_RE = re.compile(r"\b(?:DNI|SSN|PASSPORT)[:\s#-]*[A-Z0-9-]{6,12}\b", re.IGNORECASE)


def redact_pii(text: str) -> str:
    """Scrub sensitive PII (emails, phones, national IDs) prior to logging or storage.

    Uses Google Cloud DLP when USE_CLOUD_DLP=true and GCP_PROJECT_ID is set;
    otherwise applies deterministic regex scrubbing so PII never leaks in dev/tests.
    """
    if not text:
        return text

    if os.getenv("USE_CLOUD_DLP", "false").lower() == "true" and os.getenv("GCP_PROJECT_ID"):
        try:
            from google.cloud import dlp_v2

            client = dlp_v2.DlpServiceClient()
            parent = f"projects/{os.environ['GCP_PROJECT_ID']}/locations/global"
            inspect_config = {
                "info_types": [
                    {"name": "EMAIL_ADDRESS"},
                    {"name": "PHONE_NUMBER"},
                    {"name": "PERSON_NAME"},
                ]
            }
            deidentify_config = {
                "info_type_transformations": {
                    "transformations": [
                        {"primitive_transformation": {"replace_with_info_type_config": {}}}
                    ]
                }
            }
            response = client.deidentify_content(
                request={
                    "parent": parent,
                    "deidentify_config": deidentify_config,
                    "inspect_config": inspect_config,
                    "item": {"value": text},
                }
            )
            return response.item.value
        except Exception:
            # Fall back to deterministic scrubber if DLP endpoint is unreachable
            pass

    scrubbed = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    scrubbed = _NATIONAL_ID_RE.sub("[ID_REDACTED]", scrubbed)
    scrubbed = _PHONE_RE.sub("[PHONE_REDACTED]", scrubbed)
    return scrubbed


def redact_dict(payload: dict[str, Any]) -> dict[str, Any]:
    """Recursively redact string values inside structured log/memory payloads."""
    sanitized: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str):
            sanitized[key] = redact_pii(value)
        elif isinstance(value, dict):
            sanitized[key] = redact_dict(value)
        elif isinstance(value, list):
            sanitized[key] = [redact_pii(v) if isinstance(v, str) else v for v in value]
        else:
            sanitized[key] = value
    return sanitized
