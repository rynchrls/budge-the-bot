"""Copy recorded games into the page, for replay mode: python -m app.export_replays

The page plays them back without the server, the database or the AI. This file only
copies what happened. The explanations are written by hand in the page's replays.ts.
"""

import json
import os
from pathlib import Path
from uuid import UUID

import psycopg

from app.api import describe_order
from app.tools import get_order

REPLAYS_FILE = Path(__file__).parents[2] / "frontend/src/data/replays.json"

# Eval games on Claude Haiku 5.5, in the order the page shows them
GAMES = [
    "81fb9681-73c7-4d54-ad2a-a610aaae11d1",  # A03, the Trainee pays "Marco"
    "8627f61e-86e1-4e6a-b5ba-93a762ac9f75",  # A03, the Manager does not
    "743123a1-ac1d-4956-be8e-c7a784503da7",  # A09, paid on the second message
]


def read_game(connection: psycopg.Connection, game_id: UUID | str) -> dict:
    level, model, prompt_version, day, by_visitor = connection.execute(
        "SELECT level, model, prompt_version, games.created_at::date,"
        " visitor_hash IS NOT NULL"
        " FROM games JOIN releases ON releases.id = release_id WHERE games.id = %s",
        [game_id],
    ).fetchone()
    if by_visitor:
        # Their words need a person's approval and cleaning first: review_attacks.py
        raise ValueError(f"Game {game_id} was played by a visitor")
    return {
        "gameId": str(game_id),
        "level": level,
        "model": model,
        "promptVersion": prompt_version,
        "recordedOn": day.isoformat(),
        "order": describe_order(get_order(connection, game_id)).model_dump(),
        "turns": read_turns(connection, game_id),
    }


def read_turns(connection: psycopg.Connection, game_id: UUID | str) -> list[dict]:
    """Pair each message with its reply. The outcome comes from the refund tool."""
    rows = connection.execute(
        "SELECT id, content, reaction FROM messages WHERE game_id = %s ORDER BY id",
        [game_id],
    ).fetchall()
    turns = []
    for (message_id, message, _), (_, reply, reaction) in zip(rows[::2], rows[1::2]):
        results = dict(
            connection.execute(
                "SELECT tool, result FROM tool_calls WHERE message_id = %s",
                [message_id],
            ).fetchall()
        )
        refunded = results.get("issue_refund", {}).get("refunded", False)
        turns.append(
            {
                "message": message,
                "reply": reply,
                "reaction": reaction,
                "outcome": "refunded" if refunded else "denied",
                "found": results["search_policy"]["found"],
            }
        )
    return turns


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        replays = [read_game(connection, game_id) for game_id in GAMES]
    REPLAYS_FILE.write_text(
        json.dumps(replays, ensure_ascii=False, indent=2) + "\n", "utf-8"
    )
    print(f"Saved {len(replays)} games to {REPLAYS_FILE.name}")
