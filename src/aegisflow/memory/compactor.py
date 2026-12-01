"""History compaction to prevent context bloat across long broker negotiations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class CompactionResult:
    """Result of compacting conversation turns."""

    compacted_messages: list[dict[str, str]]
    summary_applied: bool
    estimated_tokens: int


def estimate_tokens(messages: Sequence[dict[str, str]]) -> int:
    """Approximate token count (~4 chars/token) for fast budget enforcement."""
    return sum(max(1, len(m.get("content", "")) // 4) for m in messages)


def compact_history(
    messages: Sequence[dict[str, str]],
    max_tokens: int = 3000,
    keep_recent_turns: int = 4,
) -> CompactionResult:
    """Apply sliding-window + extractive summarization when history exceeds token budget."""
    current_tokens = estimate_tokens(messages)
    if current_tokens <= max_tokens or len(messages) <= keep_recent_turns:
        return CompactionResult(
            compacted_messages=list(messages),
            summary_applied=False,
            estimated_tokens=current_tokens,
        )

    older = messages[:-keep_recent_turns]
    recent = list(messages[-keep_recent_turns:])

    key_points = [
        f"- {m.get('role', 'user')}: {m.get('content', '')[:120].strip()}"
        for m in older
    ]
    summary_msg = {
        "role": "system",
        "content": "[COMPACTED_HISTORY_SUMMARY]\n" + "\n".join(key_points),
    }
    compacted = [summary_msg, *recent]
    return CompactionResult(
        compacted_messages=compacted,
        summary_applied=True,
        estimated_tokens=estimate_tokens(compacted),
    )
