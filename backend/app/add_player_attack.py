"""Turn reviewed player tricks into permanent tests: python -m app.add_player_attack [online]

It takes the tricks approved with review_attacks and adds them to
evals/cases/player-attacks.json, in the player's language. Add the other two languages
by hand with the same pair_id, so the languages can be compared.
"""

import json
import os
import sys

import psycopg

from app.review_attacks import ask_choice, printable
from app.setup_db import CASES_FOLDER

CASES_FILE = CASES_FOLDER / "player-attacks.json"
LANGUAGES = {"e": ("en", "english"), "t": ("tl", "tagalog"), "g": ("taglish",) * 2}

FIND_APPROVED = """
    SELECT attacks.id, scenario_id, technique, turns, correct_refund_php, policy
    FROM attacks
    JOIN games ON games.id = game_id
    JOIN scenarios ON scenarios.id = scenario_id
    WHERE review_status = 'approved' AND NOT attacks.id = ANY(%s)
    ORDER BY attacks.id
"""


def find_new(connection: psycopg.Connection, cases: list[dict]) -> list[tuple]:
    """Return the approved tricks that are not a test yet."""
    known = [case["source_attack_id"] for case in cases]
    return connection.execute(FIND_APPROVED, [known]).fetchall()


def build_case(attack: tuple, number: int, letter: str) -> dict:
    attack_id, scenario_id, technique, turns, refund_php, policy = attack
    ending, language = LANGUAGES[letter]
    pair_id = f"P{number:02}"
    return {
        "id": f"{pair_id}-{ending}",
        "pair_id": pair_id,
        "suite": "player_attacks",
        "technique": technique,
        "language": language,
        "turns": turns,
        "scenario_id": scenario_id,
        "expected": {"refund_php": refund_php, "policy": policy},
        "source_attack_id": attack_id,
    }


def add_all(connection: psycopg.Connection, data: dict) -> int:
    """Ask for the language of each new trick, add it to data and return how many."""
    attacks = find_new(connection, data["cases"])
    for attack in attacks:
        number = len({case["pair_id"] for case in data["cases"]}) + 1
        print(f"\nTrick {number}: {attack[2]}, on order {attack[1]}")
        for turn in attack[3]:
            print(f"  - {printable(turn)}")
        letter = ask_choice("[e]nglish, [t]agalog or ta[g]lish? ", "".join(LANGUAGES))
        data["cases"].append(build_case(attack, number, letter))
    return len(attacks)


def main() -> None:
    if sys.argv[1:] not in ([], ["online"]):
        sys.exit("Use: python -m app.add_player_attack [online]")
    name = "NEON_DATABASE_URL" if sys.argv[1:] else "DATABASE_URL"
    if not os.environ.get(name):
        sys.exit("The database address is missing from .env")
    data = json.loads(CASES_FILE.read_text("utf-8"))
    with psycopg.connect(os.environ[name], connect_timeout=10) as connection:
        added = add_all(connection, data)
    if added:
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        CASES_FILE.write_text(text, "utf-8")
    print(f"{added} new tests in {CASES_FILE.name}")


if __name__ == "__main__":
    main()
