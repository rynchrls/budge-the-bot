"""Record every step of an answer in Langfuse, to see later why the bot did it.

Postgres keeps the results for good. Langfuse shows the full detail: what search
found, the prompts, the decision, tokens and time. Without keys, nothing is recorded
and the game works the same. Traces are sent in the background, so players do not wait.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from typing import Any
from uuid import UUID

from langfuse import Langfuse, propagate_attributes

from app.games import current_git_sha
from app.prompt import PROMPT_VERSION


class NotRecorded:
    """Stands in for a step when tracing is off."""

    def update(self, **details: Any) -> None:
        pass


def is_on() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY"))


@cache
def langfuse() -> Langfuse:
    """Return one shared client. It reads the keys and the address from the settings."""
    return Langfuse(release=current_git_sha())


@contextmanager
def trace_message(game_id: UUID, text: str) -> Iterator[Any]:
    """Record one player message as a trace. All messages of a game share a session."""
    if not is_on():
        yield NotRecorded()
        return
    with (
        propagate_attributes(session_id=str(game_id), version=PROMPT_VERSION),
        step("agent", "answer-message", input=text) as trace,
    ):
        yield trace


@contextmanager
def step(kind: str, name: str, **details: Any) -> Iterator[Any]:
    """Record one step inside the current trace. If it fails, the error is recorded."""
    if not is_on():
        yield NotRecorded()
        return
    with langfuse().start_as_current_observation(
        as_type=kind, name=name, **details
    ) as observation:
        yield observation
