"""Score search on its own: python -m app.score_search [trainee | senior]

The Trainee searches everything. The Senior's search leaves out what does not apply
to the order, and keeps three of the four places for policies. It asks the 40 approved questions with the same search the game uses. No AI model
answers them, so it is free and takes seconds. A question passes when an expected
document is among the results.
"""

import os
import sys
from datetime import date

import psycopg

from app.embeddings import EMBEDDING_MODEL, embed
from app.games import current_git_sha
from app.score import row, share
from app.search import (
    TOP_PASSAGES,
    Embed,
    build_query,
    search_policy,
    search_valid_policy,
)
from app.setup_db import load_cases


def ask_all(connection: psycopg.Connection, embed: Embed, level: str) -> list[dict]:
    """Search for every question and return each case with what was found."""
    results = []
    for case in load_cases("retrieval"):
        query = build_query(case["item"], case["question"])
        if level == "senior":
            day = case["ordered_on"] and date.fromisoformat(case["ordered_on"])
            passages = search_valid_policy(connection, query, embed, day)
        else:
            passages = search_policy(connection, query, embed)
        results.append({**case, "found": [passage["id"] for passage in passages]})
    return results


def passed(result: dict, places: int = TOP_PASSAGES) -> bool:
    return bool(set(result["expected"]) & set(result["found"][:places]))


def report(results: list[dict]) -> str:
    def score(chosen: list[dict], places: int = TOP_PASSAGES) -> str:
        return share(sum(passed(r, places) for r in chosen), len(chosen))

    lines = [
        row("Questions", f"Found in the top {TOP_PASSAGES}"),
        "|---|---|",
        row("**All**", score(results)),
    ]
    for key in ("group", "language"):
        for value in dict.fromkeys(result[key] for result in results):
            chosen = [result for result in results if result[key] == value]
            lines.append(row(value[0].upper() + value[1:], score(chosen)))
    lines += ["", f"Expected document in first place: {score(results, places=1)}"]

    missed = [result for result in results if not passed(result)]
    lines += ["", "| Missed | Expected | Found instead |", "|---|---|---|"]
    for result in missed:
        expected = " or ".join(result["expected"])
        lines.append(row(result["id"], expected, ", ".join(result["found"])))
    return "\n".join(lines)


if __name__ == "__main__":
    level = sys.argv[1] if len(sys.argv) > 1 else "trainee"
    if level not in ("trainee", "senior"):
        sys.exit(__doc__)
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        results = ask_all(connection, embed, level)
    provider = os.environ.get("EMBEDDING_PROVIDER", "ollama")
    print(
        f"Search for {level}, {EMBEDDING_MODEL} on {provider}, commit {current_git_sha()}, {date.today()}\n"
    )
    print(report(results))
