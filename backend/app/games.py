"""Start games, and record which version of the bot played them."""

import subprocess
from uuid import UUID

import psycopg

from app.prompt import PROMPT_VERSION


def start_game(
    connection: psycopg.Connection,
    scenario_id: str | None,
    level: str,
    model: str,
    language: str | None = None,
) -> UUID:
    release_id = find_or_add_release(connection, current_git_sha(), PROMPT_VERSION)
    return connection.execute(
        "INSERT INTO games (scenario_id, release_id, level, model, language)"
        " VALUES (%s, %s, %s, %s, %s) RETURNING id",
        [scenario_id, release_id, level, model, language],
    ).fetchone()[0]


def find_or_add_release(
    connection: psycopg.Connection, git_sha: str, prompt_version: str
) -> int:
    values = [git_sha, prompt_version]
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
