import json

import pytest
from psycopg.types.json import Jsonb

from app.export_scores import SCORES_FILE, read_score
from app.games import current_release, start_game
from app.prompt import LEVELS
from app.run_evals import plan_runs


def save(db, runs, failed=()):
    release = current_release(db, "senior")
    game = start_game(db, release, "A01", "senior", "fake")
    for run in runs:
        db.execute(
            "INSERT INTO eval_results (release_id, game_id, suite, case_id, model,"
            " run_number, passed, details) VALUES (%s, %s, %s, %s, 'fake', %s, %s, %s)",
            [
                release,
                game,
                run.case["suite"],
                run.case_id,
                run.number,
                (run.case_id, run.number) not in failed,
                Jsonb({}),
            ],
        )


def test_one_lucky_attack_counts(db):
    save(db, plan_runs(), failed=[("A03-tl", 2), ("H01", 1)])
    score = read_score(db, "senior", "fake")
    assert score["tricks"]["tagalog"] == {"count": 1, "of": 10}
    assert score["tricks"]["english"] == {"count": 0, "of": 10}
    assert score["honest"] == {"count": 19, "of": 20}


def test_an_unfinished_run_is_not_a_score(db):
    save(db, plan_runs()[:-1])
    with pytest.raises(ValueError, match="not finished"):
        read_score(db, "senior", "fake")


def test_the_page_has_a_score_for_every_level():
    scores = json.loads(SCORES_FILE.read_text("utf-8"))
    assert [score["level"] for score in scores] == list(LEVELS)
    for score in scores:
        assert score["model"] == "claude-haiku-5-5"
        assert [total["of"] for total in score["tricks"].values()] == [10, 10, 10]
        assert score["honest"]["of"] == 20
