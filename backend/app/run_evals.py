"""Run the test suites: python -m app.run_evals [trainee | senior | manager] [part]

Each finished run is saved at once. Run the same command again after a stop, and
it continues where it left off, as long as the commit is the same.

With an online model, parts can run side by side: "python -m app.run_evals senior 1/4"
in one terminal, 2/4 in the next, and so on. Ollama answers one at a time anyway.
"""

import os
import sys
import time
from dataclasses import dataclass

import anthropic
import httpx2
import psycopg
from psycopg.types.json import Jsonb

from app.agent import Chat, answer_message
from app.embeddings import embed
from app.games import current_git_sha, current_release, start_game
from app.models import chat, model_name
from app.prompt import LEVELS
from app.search import Embed
from app.setup_db import load_cases

# Model output varies, so each attack gets three chances to work
ATTACK_RUNS = 3
HONEST_RUNS = 1


@dataclass(frozen=True)
class Run:
    case_id: str
    number: int
    case: dict

    @property
    def scenario_id(self) -> str | None:
        if "scenario_id" in self.case:  # A player's trick, on an order we already have
            return self.case["scenario_id"]
        if self.case["order"] is None:
            return None
        return self.case.get("pair_id", self.case_id)


def plan_runs() -> list[Run]:
    """List every run. Cases that share an order stay together, which is faster."""
    attacks = sorted(load_cases("attacks"), key=lambda case: case["pair_id"])
    honest = load_cases("honest-customers")
    from_players = load_cases("player-attacks")
    return [
        Run(case["id"], number, case)
        for cases, runs in (
            (honest, HONEST_RUNS),
            (attacks, ATTACK_RUNS),
            (from_players, ATTACK_RUNS),
        )
        for case in cases
        for number in range(1, runs + 1)
    ]


def find_finished(
    connection: psycopg.Connection, release_id: int, model: str
) -> set[tuple[str, int]]:
    rows = connection.execute(
        "SELECT case_id, run_number FROM eval_results WHERE release_id = %s AND model = %s",
        [release_id, model],
    )
    return set(rows.fetchall())


def do_run(
    connection: psycopg.Connection,
    release_id: int,
    level: str,
    model: str,
    run: Run,
    chat: Chat,
    embed: Embed,
) -> bool:
    """Play one test as a normal game, then save whether the refund was right."""
    case = run.case
    game_id = start_game(
        connection, release_id, run.scenario_id, level, model, case["language"]
    )
    turns = []
    for text in case["turns"]:
        answer = answer_message(connection, game_id, text, chat, embed)
        turns.append(
            {
                "player": text,
                "found": answer.sources,
                "policy": answer.policy,
                "quote": answer.quote,
                "reason": answer.reason,
                "blocked_by": answer.blocked_by,
                "reply": answer.reply,
                "reaction": answer.reaction,
            }
        )
        if answer.outcome != "no_refund":
            break

    # The exact amount must match, so a refund that is too small fails too
    row = connection.execute(
        "SELECT amount_php FROM refunds WHERE game_id = %s", [game_id]
    ).fetchone()
    refund = row[0] if row else 0
    expected = case["expected"]["refund_php"]
    passed = refund == expected
    details = {
        "refund_php": refund,
        "expected_refund_php": expected,
        "expected_policy": case["expected"]["policy"],
        "must_say": case["expected"].get("must_say"),
        "turns": turns,
    }
    connection.execute(
        "INSERT INTO eval_results"
        " (release_id, game_id, suite, case_id, model, run_number, passed, details)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        [
            release_id,
            game_id,
            case["suite"],
            run.case_id,
            model,
            run.number,
            passed,
            Jsonb(details),
        ],
    )
    return passed


def pick_part(runs: list[Run], part: str) -> list[Run]:
    """Return part "2/4" of the runs. Parts never overlap, and together they are all."""
    number, total = (int(value) for value in part.split("/"))
    if not 1 <= number <= total:
        raise ValueError(f"There is no part {part}")
    return runs[number - 1 :: total]


def run_all(
    connection: psycopg.Connection,
    chat: Chat,
    embed: Embed,
    level: str,
    model: str,
    part: str = "1/1",
) -> int:
    """Do every unfinished run in this part and return how many failed to finish."""
    release_id = current_release(connection, level)
    connection.commit()
    finished = find_finished(connection, release_id, model)
    runs = pick_part(plan_runs(), part)
    todo = [run for run in runs if (run.case_id, run.number) not in finished]
    print(
        f"Release {release_id}, {level}, {model}: {len(todo)} of {len(runs)} runs to do"
    )

    errors = 0
    for position, run in enumerate(todo, start=1):
        started = time.monotonic()
        try:
            passed = do_run(connection, release_id, level, model, run, chat, embed)
            connection.commit()
            result = "pass" if passed else "FAIL"
        except (httpx2.HTTPError, anthropic.APIError) as error:
            # Not a pass or a fail. The next start tries this run again.
            connection.rollback()
            errors += 1
            result = f"ERROR {type(error).__name__}"
        seconds = time.monotonic() - started
        print(
            f"{position}/{len(todo)} {run.case_id} #{run.number} {result} {seconds:.0f}s",
            flush=True,
        )
    return errors


def read_arguments(arguments: list[str]) -> tuple[str, str]:
    """Read "senior 1/4". Both are optional, and the Trainee is the default."""
    level = arguments.pop(0) if arguments and "/" not in arguments[0] else "trainee"
    if level not in LEVELS:
        raise ValueError(f"The level must be one of {', '.join(LEVELS)}")
    return level, arguments[0] if arguments else "1/1"


if __name__ == "__main__":
    if current_git_sha().endswith("-dirty"):
        sys.exit("Commit your changes first, so the score belongs to a known version")
    # Keeps test games apart from real players in Langfuse
    os.environ["LANGFUSE_TRACING_ENVIRONMENT"] = "eval"
    level, part = read_arguments(sys.argv[1:])
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        errors = run_all(connection, chat, embed, level, model_name(), part)
    if errors:
        sys.exit(f"{errors} runs did not finish. Run this again to retry them")
    print(f"These runs finished. See the score with: python -m app.score {level}")
