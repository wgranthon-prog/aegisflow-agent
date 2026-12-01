"""Secure Secret Manager & environment configuration (zero hardcoded keys)."""

from __future__ import annotations

import os
from functools import lru_cache


@lru_cache(maxsize=16)
def get_secret(secret_id: str, default: str | None = None) -> str:
    """Retrieve a secret from Google Cloud Secret Manager or fallback to env var.

    In production (USE_SECRET_MANAGER=true), fetches the latest version from
    projects/{GCP_PROJECT_ID}/secrets/{secret_id}/versions/latest.
    In local synthetic mode, reads from environment variables without hardcoding.
    """
    use_sm = os.getenv("USE_SECRET_MANAGER", "false").lower() == "true"
    project_id = os.getenv("GCP_PROJECT_ID", "")

    if use_sm and project_id:
        from google.cloud import secretmanager  # lazy import for local dev

        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8")

    env_val = os.getenv(secret_id, default)
    if env_val is None:
        raise RuntimeError(
            f"Secret '{secret_id}' not found. Configure Secret Manager or set env var."
        )
    return env_val
