"""Record every step of an answer in Langfuse, to see later why the bot did it.

Postgres keeps the results for good. Langfuse shows the full detail: what search
found, the prompts, the decision, tokens and time. Without keys, nothing is recorded
and the game works the same. Traces are sent in the background, so players do not wait.
"""

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from typing import Any
from uuid import UUID

import httpx
from langfuse import Langfuse, propagate_attributes
from langfuse.api.core.api_error import ApiError
from langfuse.span_filter import is_langfuse_span

from app.games import MAX_TRIES, current_git_sha
from app.prompt import PROMPT_VERSIONS

# A player waits for this when a game starts, so give up quickly
DELETE_TIMEOUT_SECONDS = 5

log = logging.getLogger(__name__)


class NotRecorded:
    """Stands in for a step when tracing is off."""

    def update(self, **details: Any) -> None:
        pass


def is_on() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY"))


@cache
def langfuse() -> Langfuse:
    """Return one shared client. It reads the keys and the address from the settings."""
    # The Anthropic package records its calls too, which would count each cost twice
    return Langfuse(release=current_git_sha(), should_export_span=is_langfuse_span)


def trace_id(game_id: UUID, try_number: int) -> str:
    """Work out a trace's ID from its game, so it can be deleted without finding it.

    Langfuse's free plan hides traces after 30 days but keeps them. If the model
    fails and the player sends the message again, both attempts share one trace.
    """
    return Langfuse.create_trace_id(seed=f"{game_id}:{try_number}")


def delete_traces(game_ids: list[UUID]) -> bool:
    """Delete every trace of these games. Return False if it has to be tried again."""
    if not is_on() or not game_ids:
        return True
    ids = [trace_id(game, n) for game in game_ids for n in range(1, MAX_TRIES + 1)]
    try:
        langfuse().api.trace.delete_multiple(
            trace_ids=ids,
            request_options={"timeout_in_seconds": DELETE_TIMEOUT_SECONDS},
        )
    except (ApiError, httpx.HTTPError) as error:
        # Never stop a new game over this. The next one tries again.
        log.warning("Old traces were not deleted: %s", type(error).__name__)
        return False
    return True


@contextmanager
def trace_message(
    game_id: UUID, try_number: int, text: str, level: str
) -> Iterator[Any]:
    """Record one player message as a trace. All messages of a game share a session."""
    if not is_on():
        yield NotRecorded()
        return
    with (
        propagate_attributes(session_id=str(game_id), version=PROMPT_VERSIONS[level]),
        step(
            "agent",
            "answer-message",
            input=text,
            trace_context={"trace_id": trace_id(game_id, try_number)},
        ) as trace,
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
