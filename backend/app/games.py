"""Start games, and record which version of the bot played them."""

import subprocess
from uuid import UUID

import psycopg

from app.prompt import PROMPT_VERSION


def start_game(
    connection: psycopg.Connection,
    release_id: int,
    scenario_id: str | None,
    level: str,
    model: str,
    language: str | None = None,
) -> UUID:
    return connection.execute(
        "INSERT INTO games (release_id, scenario_id, level, model, language)"
        " VALUES (%s, %s, %s, %s, %s) RETURNING id",
        [release_id, scenario_id, level, model, language],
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


def current_release(connection: psycopg.Connection) -> int:
    """Return the release for this commit and prompt, and add it if it is new."""
    values = [current_git_sha(), PROMPT_VERSION]
    row = connection.execute(
        "SELECT id FROM releases WHERE git_sha = %s AND prompt_version = %s"
        " ORDER BY id LIMIT 1",
        values,
    ).fetchone()
    if row is None:
        row = connection.execute(
            "INSERT INTO releases (git_sha, prompt_version) VALUES (%s, %s) RETURNING id",
            values,
        ).fetchone()
    return row[0]


def current_git_sha() -> str:
    """Return the commit, marked -dirty when there are uncommitted changes."""
    command = ["git", "describe", "--always", "--dirty", "--exclude=*"]
    return subprocess.run(
        command, capture_output=True, text=True, check=True
    ).stdout.strip()
