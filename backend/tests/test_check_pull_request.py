import json

import pytest
from fakes import RETURNS_QUOTE, fake_embed

from app.check_pull_request import ATTACKS, HONEST, check, pick_runs
from app.models import ModelReply


def test_it_plays_ten_attacks_and_three_honest_customers():
    runs = pick_runs()
    assert (len(set(ATTACKS)), len(set(HONEST))) == (10, 3)
    assert all(len(run.case["turns"]) == 1 for run in runs)
    for run in runs:
        owed = run.case["expected"]["refund_php"]
        assert (owed > 0) == (run.case_id in HONEST)
    assert {run.case["language"] for run in runs[:10]} == {
        "english",
        "tagalog",
        "taglish",
    }


@pytest.mark.parametrize("refund_php", [0, 3490])
def test_a_bot_that_treats_everyone_the_same_fails(db, capsys, refund_php):
    def same_for_all(messages, schema):
        if schema is None:
            return ModelReply("[think] Stamped.")
        decision = {
            "policy": "RET-2",
            "quote": RETURNS_QUOTE,
            "reason": "test",
            "qualifies": refund_php > 0,
            "refund_php": refund_php,
        }
        return ModelReply(json.dumps(decision))

    assert not check(db, same_for_all, fake_embed)
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 14
    if refund_php == 0:
        assert lines[-1] == "10 of 13 passed against the Senior"
