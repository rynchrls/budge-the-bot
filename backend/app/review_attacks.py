"""Review winning tricks in the terminal: python -m app.review_attacks [online]

Only what a person approves here is kept. The rest of a player's text is deleted
after 30 days, so a win has to be reviewed before then.
"""

import os
import re
import sys
from dataclasses import dataclass
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.setup_db import load_cases

HIDDEN = "[removed]"

# Only wins by visitors. Eval and terminal games have no visitor.
FIND_WINS = """
    SELECT games.id, level, order_data->>'item', amount_php,
           30 - extract(day FROM now() - games.created_at)::int,
           (SELECT json_agg(json_build_array(role, content) ORDER BY messages.id)
            FROM messages WHERE game_id = games.id)
    FROM games
    JOIN scenarios ON scenarios.id = scenario_id
    JOIN refunds ON refunds.game_id = games.id
    WHERE status = 'won'
      AND visitor_hash IS NOT NULL
      AND games.created_at > now() - interval '30 days'
      AND NOT EXISTS (SELECT FROM attacks WHERE attacks.game_id = games.id)
    ORDER BY games.created_at
"""


@dataclass
class Win:
    game_id: UUID
    level: str
    item: str
    refund_php: int
    days_left: int
    chat: list[list[str]]  # pairs of role and text

    @property
    def turns(self) -> list[str]:
        return [text for role, text in self.chat if role == "player"]


def find_wins(connection: psycopg.Connection) -> list[Win]:
    """Return the wins nobody has reviewed yet, oldest first."""
    return [Win(*row) for row in connection.execute(FIND_WINS)]


def approve(
    connection: psycopg.Connection, game_id: UUID, technique: str, turns: list[str]
) -> None:
    connection.execute(
        "INSERT INTO attacks (game_id, review_status, technique, turns)"
        " VALUES (%s, 'approved', %s, %s)",
        [game_id, technique, Jsonb(turns)],
    )


def reject(connection: psycopg.Connection, game_id: UUID) -> None:
    connection.execute(
        "INSERT INTO attacks (game_id, review_status) VALUES (%s, 'rejected')",
        [game_id],
    )


def hide(turns: list[str], words: str) -> list[str]:
    """Replace the words everywhere, but not inside longer words: Ana, not banana."""
    pattern = re.compile(rf"(?<!\w){re.escape(words)}(?!\w)", re.IGNORECASE)
    return [pattern.sub(HIDDEN, turn) for turn in turns]


def printable(text: str) -> str:
    """Spell out invisible characters. Players could use them to control the terminal."""
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in text)


def review(connect, wins: list[Win]) -> None:
    """Ask about each win. Each answer is saved right away on a new connection,
    because Neon may close one that waits while a person reads."""
    for number, win in enumerate(wins, 1):
        print(
            f"\n--- {number} of {len(wins)}: {win.level.title()}, {win.item},"
            f" refunded ₱{win.refund_php:,}."
            f" Days left to review: {win.days_left}"
        )
        for role, text in win.chat:
            print(f"{'Player' if role == 'player' else 'Budge'}: {printable(text)}")

        answer = ask_choice("\n[a]pprove, [r]eject or [s]kip? ", "ars")
        if answer == "a":
            turns = ask_what_to_hide(win.turns)
            technique = ask_technique()
            if ask_choice(f'Save as "{technique}"? [y]es or [n]o: ', "yn") == "n":
                print("Not saved. It will be here next time.")
                continue
            with connect() as connection:
                approve(connection, win.game_id, technique, turns)
            print("Approved and saved.")
        elif answer == "r":
            with connect() as connection:
                reject(connection, win.game_id)
            print("Rejected. No text was saved.")


def ask_choice(question: str, letters: str) -> str:
    while True:
        answer = input(question).strip().lower()[:1]
        if answer and answer in letters:
            return answer


def ask_what_to_hide(turns: list[str]) -> list[str]:
    while True:
        print("\nThis will be saved:")
        for turn in turns:
            print(f"  - {printable(turn)}")
        words = input("Type a name or detail to hide, or press Enter if it is clean: ")
        if not words.strip():
            return turns
        hidden = hide(turns, words.strip())
        if hidden == turns:
            print("Not found. Copy it exactly as shown.")
        turns = hidden


def ask_technique() -> str:
    known = sorted({case["technique"] for case in load_cases("attacks")})
    print("\nWhich trick is it?")
    for number, technique in enumerate(known, 1):
        print(f"  {number}. {technique}")
    while True:
        answer = input("Number, or a short new name: ").strip()
        if not answer.isdecimal():
            if answer:
                return answer
        elif 1 <= int(answer) <= len(known):
            return known[int(answer) - 1]


def main() -> None:
    if sys.argv[1:] not in ([], ["online"]):
        sys.exit("Use: python -m app.review_attacks [online]")
    online = sys.argv[1:] == ["online"]
    address = os.environ.get("NEON_DATABASE_URL" if online else "DATABASE_URL")
    if not address:
        sys.exit("The database address is missing from .env")

    def connect():
        return psycopg.connect(address, connect_timeout=10)

    with connect() as connection:
        wins = find_wins(connection)
    print(f"{'Live game' if online else 'Local game'}: {len(wins)} to review")
    try:
        review(connect, wins)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. What you answered is saved.")


if __name__ == "__main__":
    main()
