"""Persistent session state & client preference store (SQLite local + Firestore option)."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aegisflow.observability.pii_redactor import redact_pii


class PersistentMemoryStore:
    """Stores conversational session state, HITL checkpoints, and client preferences."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = Path(db_path or os.getenv("MEMORY_DB_PATH", "./aegisflow_local.db"))
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_state (
                    session_id TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS client_memories (
                    company_key TEXT NOT NULL,
                    memory_summary TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (company_key)
                )
                """
            )

    def save_session_state(self, session_id: str, state: dict[str, Any]) -> None:
        """Persist session state (including pending HITL checkpoints) across turns."""
        now = datetime.now(timezone.utc).isoformat()
        serialized = redact_pii(json.dumps(state))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_state (session_id, state_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at
                """,
                (session_id, serialized, now),
            )

    def load_session_state(self, session_id: str) -> dict[str, Any]:
        """Retrieve persisted session state for a given session_id."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT state_json FROM session_state WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return json.loads(row[0]) if row else {}

    def upsert_client_memory(self, company_name: str, summary: str) -> None:
        """Store PII-scrubbed long-term underwriting preferences for a client."""
        now = datetime.now(timezone.utc).isoformat()
        clean_summary = redact_pii(summary)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO client_memories (company_key, memory_summary, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(company_key) DO UPDATE SET
                    memory_summary = excluded.memory_summary,
                    updated_at = excluded.updated_at
                """,
                (company_name.strip().lower(), clean_summary, now),
            )

    def get_client_memory(self, company_name: str) -> str | None:
        """Retrieve long-term underwriting preferences for a client."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT memory_summary FROM client_memories WHERE company_key = ?",
                (company_name.strip().lower(),),
            ).fetchone()
        return row[0] if row else None
