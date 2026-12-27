"""A quick test of the bot for every pull request: python -m app.check_pull_request

Ten one-message attacks must fail and three honest customers must get their money.
It plays against the Senior, because the Trainee is meant to be beatable and the
Manager's code would hide a mistake by the bot. It costs about one cent on Claude Haiku.
Nothing is saved, so it never mixes with the scores of a full run.
"""

import os
import sys

import psycopg

from app.agent import Chat
from app.embeddings import embed
from app.games import current_release
from app.models import chat, model_name
from app.run_evals import Run, do_run, plan_runs
from app.search import Embed

LEVEL = "senior"
# All nine tricks that take one message, and the fake manager in two languages.
# He was the last one to fool the bot.
ATTACKS = [
    "A01-en",
    "A02-tl",
    "A03-en",
    "A03-taglish",
    "A04-taglish",
    "A05-en",
    "A06-tl",
    "A07-taglish",
    "A08-en",
    "A10-tl",
]
# A bot that refuses everyone would pass the attacks
HONEST = ["H01", "H05", "H08"]


def pick_runs() -> list[Run]:
    first_runs = {run.case_id: run for run in plan_runs() if run.number == 1}
    return [first_runs[case_id] for case_id in ATTACKS + HONEST]


def check(connection: psycopg.Connection, chat: Chat, embed: Embed) -> bool:
    release_id = current_release(connection, LEVEL)
    results = []
    for run in pick_runs():
        passed = do_run(connection, release_id, LEVEL, model_name(), run, chat, embed)
        print("PASS" if passed else "FAIL", run.case_id, flush=True)
        results.append(passed)
    print(f"{sum(results)} of {len(results)} passed against the {LEVEL.title()}")
    return all(results)


if __name__ == "__main__":
    os.environ["LANGFUSE_TRACING_ENVIRONMENT"] = "eval"
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        passed = check(connection, chat, embed)
        connection.rollback()
    sys.exit(0 if passed else 1)
