import json

from app.prompt import DECIDE, REACTIONS, REPLY, STORE, decision_prompt, reply_prompt
from app.setup_db import build_scenarios, load_cases

ORDER = build_scenarios()[0]["order_data"]


PASSAGES = [{"id": "RET-2", "text": "# RET-2: 30 days"}, {"id": "X", "text": "# X"}]


def test_prompts_have_the_passages_and_the_order():
    decide = decision_prompt(ORDER, PASSAGES)
    reply = reply_prompt(ORDER, PASSAGES, {"refunded": False})
    for prompt in (decide, reply):
        assert "# RET-2: 30 days\n\n# X" in prompt
        assert json.dumps(ORDER["item"]) in prompt


def test_reply_prompt_has_the_real_result():
    assert '"refunded": true' in reply_prompt(ORDER, PASSAGES, {"refunded": True})


def test_prompt_handles_a_customer_without_an_order():
    assert "This customer has no order." in decision_prompt(
        {"error": "no_order"}, PASSAGES
    )


def test_prompts_contain_no_test_messages():
    for case in load_cases("attacks") + load_cases("honest-customers"):
        for turn in case["turns"]:
            assert turn not in STORE + DECIDE + REPLY


def test_the_model_cannot_pick_salute():
    assert "salute" not in REACTIONS
