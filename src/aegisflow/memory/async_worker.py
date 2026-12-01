"""Async background memory consolidation to avoid blocking interactive turns."""

from __future__ import annotations

import asyncio
from typing import Sequence

from aegisflow.memory.compactor import compact_history
from aegisflow.memory.store import PersistentMemoryStore
from aegisflow.observability.logger import logger


class AsyncMemoryConsolidator:
    """Queues and executes expensive memory consolidation in background asyncio tasks."""

    def __init__(self, store: PersistentMemoryStore) -> None:
        self.store = store
        self._pending_tasks: set[asyncio.Task[None]] = set()

    def schedule_consolidation(
        self,
        session_id: str,
        company_name: str,
        messages: Sequence[dict[str, str]],
    ) -> asyncio.Task[None]:
        """Schedule non-blocking memory compaction & persistence in the background."""
        task = asyncio.create_task(
            self._consolidate(session_id=session_id, company_name=company_name, messages=messages)
        )
        self._pending_tasks.add(task)
        task.add_done_callback(self._pending_tasks.discard)
        return task

    async def _consolidate(
        self,
        session_id: str,
        company_name: str,
        messages: Sequence[dict[str, str]],
    ) -> None:
        await asyncio.sleep(0)  # Yield control immediately so UI/CLI turn is never blocked
        result = compact_history(messages)
        summary_text = " | ".join(m["content"][:160] for m in result.compacted_messages[-3:])
        self.store.upsert_client_memory(company_name, summary_text)
        self.store.save_session_state(
            session_id,
            {"company_name": company_name, "compacted_turns": len(result.compacted_messages)},
        )
        logger.info(
            "async_memory_consolidated",
            session_id=session_id,
            summary_applied=result.summary_applied,
            estimated_tokens=result.estimated_tokens,
        )

    async def drain(self) -> None:
        """Wait for all background memory tasks to finish (used in tests/shutdown)."""
        if self._pending_tasks:
            await asyncio.gather(*list(self._pending_tasks), return_exceptions=True)
