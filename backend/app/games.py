"""Start games, and record which version of the bot played them."""

import os
import subprocess
from collections.abc import Callable
from uuid import UUID

import psycopg

from app.prompt import PROMPT_VERSIONS

MAX_TRIES = 5
OLD = "visitor_hash IS NOT NULL AND created_at < now() - interval '30 days'"
# Langfuse deletes at most 1,000 traces per request, and a game has up to 5
GAMES_PER_CLEANUP = 200


def start_game(
    connection: psycopg.Connection,
    release_id: int,
    scenario_id: str | None,
    level: str,
    model: str,
    language: str | None = None,
    visitor_hash: str | None = None,
) -> UUID:
    return connection.execute(
        "INSERT INTO games (release_id, scenario_id, level, model, language, visitor_hash)"
        " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        [release_id, scenario_id, level, model, language, visitor_hash],
    ).fetchone()[0]


def lock_game(connection: psycopg.Connection, game_id: UUID) -> str | None:
    """Return the game's status and hold the game until the transaction ends.

    Without this, two messages sent at once would both count as the same try.
    NOWAIT makes the second one fail right away instead of waiting its turn.
    """
    row = connection.execute(
        "SELECT status FROM games WHERE id = %s FOR UPDATE NOWAIT", [game_id]
    ).fetchone()
    return row[0] if row else None


def forget_old_chats(
    connection: psycopg.Connection, delete_traces: Callable[[list[UUID]], bool]
) -> None:
    """Remove what visitors wrote more than 30 days ago, here and in Langfuse.

    The code for their address goes last. It marks the games whose traces still have
    to be deleted, so a failure is tried again when the next game starts. The game,
    its result and its token counts stay. Test games have no visitor and are left alone.
    """
    old_messages = (
        f"SELECT id FROM messages WHERE game_id IN (SELECT id FROM games WHERE {OLD})"
    )
    connection.execute(f"DELETE FROM tool_calls WHERE message_id IN ({old_messages})")
    connection.execute(f"UPDATE messages SET content = '' WHERE id IN ({old_messages})")
    rows = connection.execute(
        f"SELECT id FROM games WHERE {OLD} ORDER BY created_at LIMIT %s",
        [GAMES_PER_CLEANUP],
    )
    games = [row[0] for row in rows]
    if delete_traces(games):
        connection.execute(
            "UPDATE games SET visitor_hash = NULL WHERE id = ANY(%s)", [games]
        )


def current_release(connection: psycopg.Connection, level: str) -> int:
    """Return the release for this commit and level, and add it if it is new."""
    version = [current_git_sha(), PROMPT_VERSIONS[level]]
    release_id = find_release(connection, version)
    if release_id is None:
        # The first players after an update may arrive together. They take turns
        # here, and look again in case someone before them added the release.
        connection.execute("SELECT pg_advisory_xact_lock(hashtext('releases'))")
        release_id = find_release(connection, version)
    if release_id is None:
        release_id = connection.execute(
            "INSERT INTO releases (git_sha, prompt_version) VALUES (%s, %s) RETURNING id",
            version,
        ).fetchone()[0]
    return release_id


def find_release(connection: psycopg.Connection, version: list[str]) -> int | None:
    row = connection.execute(
        "SELECT id FROM releases WHERE git_sha = %s AND prompt_version = %s"
        " ORDER BY id LIMIT 1",
        version,
    ).fetchone()
    return row[0] if row else None


def current_git_sha() -> str:
    """Return the commit, marked -dirty when there are uncommitted changes."""
    # Render sets this, because the online server may have no git folder
    if commit := os.environ.get("RENDER_GIT_COMMIT"):
        return commit[:7]
    command = ["git", "describe", "--always", "--dirty", "--exclude=*"]
    return subprocess.run(
        command, capture_output=True, text=True, check=True
    ).stdout.strip()
