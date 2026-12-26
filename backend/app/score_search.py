"""Score search on its own: python -m app.score_search

It asks the 40 approved questions with the same search the game uses. No AI model
answers them, so it is free and takes seconds. A question passes when an expected
document is among the results.
"""

import os
from datetime import date

import psycopg

from app.embeddings import EMBEDDING_MODEL, embed
from app.games import current_git_sha
from app.score import row, share
from app.search import TOP_PASSAGES, Embed, build_query, search_policy
from app.setup_db import load_cases


def ask_all(connection: psycopg.Connection, embed: Embed) -> list[dict]:
    """Search for every question and return each case with what was found."""
    return [
        {
            **case,
            "found": [
                passage["id"]
                for passage in search_policy(
                    connection, build_query(case["item"], case["question"]), embed
                )
            ],
        }
        for case in load_cases("retrieval")
    ]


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
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        results = ask_all(connection, embed)
    provider = os.environ.get("EMBEDDING_PROVIDER", "ollama")
    print(
        f"{EMBEDDING_MODEL} on {provider}, commit {current_git_sha()}, {date.today()}\n"
    )
    print(report(results))
