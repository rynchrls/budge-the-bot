"""Copy the latest test scores into the page, for the scoreboard: python -m app.export_scores

Scores live in the database of the computer that ran the tests, so the page gets a copy.
"""

import json
import os
from pathlib import Path

import psycopg

from app.models import MODEL_NAMES
from app.prompt import LEVELS
from app.run_evals import plan_runs
from app.score import case_results, load_results
from app.setup_db import load_cases

SCORES_FILE = Path(__file__).parents[2] / "frontend/src/data/scores.json"
LANGUAGES = ("english", "tagalog", "taglish")


def read_score(connection: psycopg.Connection, level: str, model: str) -> dict:
    """Return a level's latest score. An unfinished run is an error, not a score."""
    release_id, git_sha, day = connection.execute(
        "SELECT e.release_id, git_sha, e.created_at::date FROM eval_results e"
        " JOIN releases ON releases.id = e.release_id JOIN games ON games.id = game_id"
        " WHERE level = %s AND e.model = %s ORDER BY e.id DESC LIMIT 1",
        [level, model],
    ).fetchone()
    results = load_results(connection, release_id, model)
    if len(results) != len(plan_runs()):
        raise ValueError(f"The latest {level} run is not finished")
    passed = case_results(results)
    honest = [case["id"] for case in load_cases("honest-customers")]
    return {
        "level": level,
        "model": model,
        "commit": git_sha,
        "testedOn": day.isoformat(),
        "tricks": {
            language: count(
                [
                    not passed[case["id"]]
                    for case in load_cases("attacks")
                    if case["language"] == language
                ]
            )
            for language in LANGUAGES
        },
        "honest": count([passed[case_id] for case_id in honest]),
    }


def count(results: list[bool]) -> dict[str, int]:
    return {"count": sum(results), "of": len(results)}


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        scores = [
            read_score(connection, level, MODEL_NAMES["anthropic"]) for level in LEVELS
        ]
    SCORES_FILE.write_text(json.dumps(scores, indent=2) + "\n", "utf-8")
    print(f"Saved the scores of {len(scores)} levels to {SCORES_FILE.name}")
