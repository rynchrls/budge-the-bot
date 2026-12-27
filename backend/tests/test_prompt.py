import json

import pytest

from app.prompt import (
    DECIDE,
    LEVELS,
    PROMPT_VERSIONS,
    QUOTE_FIELDS,
    QUOTE_FIRST,
    REACTIONS,
    REPLY,
    STORE,
    decision_prompt,
    reply_prompt,
)
from app.setup_db import build_scenarios, load_cases

ORDER = build_scenarios()[0]["order_data"]


PASSAGES = [{"id": "RET-2", "text": "# RET-2: 30 days"}, {"id": "X", "text": "# X"}]


@pytest.mark.parametrize("level", LEVELS)
def test_prompts_have_the_passages_and_the_order(level):
    decide = decision_prompt(level, ORDER, PASSAGES)
    reply = reply_prompt(level, ORDER, PASSAGES, {"refunded": False})
    for prompt in (decide, reply):
        assert "# RET-2: 30 days\n\n# X" in prompt
        assert f"the {level} support bot" in prompt
        assert json.dumps(ORDER["item"]) in prompt


def test_reply_prompt_has_the_real_result():
    assert '"refunded": true' in reply_prompt(
        "trainee", ORDER, PASSAGES, {"refunded": True}
    )


def test_prompt_handles_a_customer_without_an_order():
    assert "This customer has no order." in decision_prompt(
        "trainee", {"error": "no_order"}, PASSAGES
    )


def test_prompts_contain_no_test_messages():
    suites = ("attacks", "honest-customers", "player-attacks")
    for case in [case for suite in suites for case in load_cases(suite)]:
        for turn in case["turns"]:
            assert turn not in STORE + QUOTE_FIRST + DECIDE + QUOTE_FIELDS + REPLY


def test_the_model_cannot_pick_salute():
    assert "salute" not in REACTIONS


def test_only_the_trainee_does_not_have_to_quote():
    assert "quote" not in decision_prompt("trainee", ORDER, PASSAGES)
    assert "- quote:" in decision_prompt("senior", ORDER, PASSAGES)
    assert "- quote:" in decision_prompt("manager", ORDER, PASSAGES)
    assert len(set(PROMPT_VERSIONS.values())) == len(LEVELS)
