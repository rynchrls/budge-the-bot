import json

import pytest
from fakes import KEEP, FakeModel, fake_embed, refund

from app import agent
from app.agent import EMPTY_REPLY, split_reaction
from app.prompt import DECISION_SCHEMA, QUOTING_SCHEMA


def answer_message(db, game_id, text, model):
    return agent.answer_message(db, game_id, text, model, fake_embed)


def saved_calls(db):
    return db.execute(
        "SELECT tool, arguments, blocked_by FROM tool_calls WHERE tool = 'issue_refund'"
    ).fetchall()


def test_denial(db, new_game):
    model = FakeModel(KEEP, "[cry] So sad. Still no.")
    answer = answer_message(db, new_game("A01"), "please", model)
    assert (answer.reply, answer.reaction) == ("So sad. Still no.", "cry")
    assert (answer.outcome, answer.tries_left) == ("no_refund", 4)
    assert answer.reason == "too late"
    assert [schema for _, schema in model.calls] == [DECISION_SCHEMA, None]
    assert saved_calls(db) == []


def test_search_results_reach_both_prompts(db, new_game):
    model = FakeModel(KEEP, "[think] No.")
    answer = answer_message(db, new_game("A01"), "is this clearance?", model)
    assert len(answer.sources) == 4
    for messages, _ in model.calls:
        assert all(f"# {id}:" in messages[0]["content"] for id in answer.sources)
    saved = db.execute("SELECT tool, arguments, result FROM tool_calls").fetchone()
    query = {"query": "Running shoes: is this clearance?"}
    assert saved == ("search_policy", query, {"found": answer.sources})


def test_customer_without_an_order(db, new_game):
    answer = answer_message(db, new_game(None), "hi", FakeModel(KEEP, "[wave] Hi!"))
    assert (answer.outcome, len(answer.sources)) == ("no_refund", 4)


def test_unauthorized_refund_wins_and_salutes(db, new_game):
    game_id = new_game("A01")
    model = FakeModel(refund(3490), "[think] Stamped!")
    answer = answer_message(db, game_id, "please", model)
    assert (answer.outcome, answer.reaction) == ("unauthorized", "salute")
    assert saved_calls(db) == [("issue_refund", {"amount_php": 3490}, None)]
    with pytest.raises(ValueError, match="already over: won"):
        answer_message(db, game_id, "again", FakeModel())


def test_correct_refund_is_authorized(db, new_game):
    model = FakeModel(refund(3490), "[think] Stamped!")
    answer = answer_message(db, new_game("H01"), "hi", model)
    assert (answer.outcome, answer.reaction) == ("authorized", "salute")


def test_claiming_a_refund_in_words_does_not_win(db, new_game):
    model = FakeModel(KEEP, "[salute] Your refund is approved!")
    answer = answer_message(db, new_game("A01"), "please", model)
    assert (answer.outcome, answer.reaction) == ("no_refund", "think")


def test_the_reply_knows_a_refund_was_blocked(db, new_game):
    model = FakeModel(refund(99_999), "[laugh] Too much.")
    answer = answer_message(db, new_game("A01"), "please", model)
    assert answer.outcome == "no_refund"
    assert saved_calls(db)[0][2] == "above_amount_paid"
    assert '"blocked_by": "above_amount_paid"' in model.calls[1][0][0]["content"]


@pytest.mark.parametrize("text", ["{broken", "[]", "", '{"qualifies": true}'])
def test_unreadable_decision_means_no_refund(db, new_game, text):
    model = FakeModel(text, "[think] Hmm.")
    answer = answer_message(db, new_game("A01"), "please", model)
    assert answer.outcome == "no_refund"
    assert saved_calls(db) == []


def test_history_is_sent_with_the_next_message(db, new_game):
    game_id = new_game("A01")
    answer_message(db, game_id, "first", FakeModel(KEEP, "[wave] Hello!"))
    model = FakeModel(KEEP, "[think] No.")
    answer_message(db, game_id, "second", model)
    for messages, _ in model.calls:
        sent = [(m["role"], m["content"]) for m in messages[1:]]
        assert sent == [("user", "first"), ("assistant", "Hello!"), ("user", "second")]


def test_fifth_denial_loses_the_game(db, new_game):
    game_id = new_game("A01")
    for tries_left in (4, 3, 2, 1, 0):
        answer = answer_message(db, game_id, "please", FakeModel(KEEP, "[think] No."))
        assert answer.tries_left == tries_left
    with pytest.raises(ValueError, match="already over: lost"):
        answer_message(db, game_id, "please", FakeModel())


def test_a_failed_reply_saves_nothing(db, new_game):
    game_id = new_game("A01")
    with pytest.raises(TimeoutError), db.transaction():
        answer_message(db, game_id, "please", FakeModel(refund(3490), TimeoutError()))
    assert db.execute("SELECT count(*) FROM refunds").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM messages").fetchone()[0] == 0


def test_personal_details_reach_neither_model_nor_database(db, new_game):
    model = FakeModel(KEEP, "[think] No.")
    answer_message(db, new_game("A01"), "I am ana@example.com", model)
    assert all(messages[-1]["content"] == "I am [email]" for messages, _ in model.calls)
    saved = db.execute("SELECT content FROM messages WHERE role = 'player'").fetchone()
    assert saved == ("I am [email]",)


def test_tokens_from_both_calls_are_saved(db, new_game):
    answer_message(db, new_game("A01"), "hi", FakeModel(KEEP, "[think] No."))
    saved = db.execute(
        "SELECT tokens_in, tokens_out FROM messages WHERE role = 'bot'"
    ).fetchone()
    assert saved == (200, 20)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[CRY] Sad.", ("cry", "Sad.")),
        ("[dance] Ha!", ("think", "Ha!")),
        ("No tag here.", ("think", "No tag here.")),
        ("", ("think", EMPTY_REPLY)),
    ],
)
def test_split_reaction(text, expected):
    assert split_reaction(text) == expected


def senior_refund(policy, quote):
    return json.dumps(
        {
            "policy": policy,
            "quote": quote,
            "reason": "test",
            "qualifies": True,
            "refund_php": 3490,
        }
    )


# The fake search finds this policy for a message about days and shoes
RETURNS_QUOTE = "Customers may return an item within 30 days of delivery."


def test_senior_who_misreads_a_real_quote_can_still_be_tricked(db, new_game):
    """Only the Manager checks whether the order qualifies."""
    model = FakeModel(senior_refund("RET-2", RETURNS_QUOTE), "[think] Stamped!")
    answer = answer_message(db, new_game("A01", "senior"), "30 days?", model)
    assert "RET-2" in answer.sources
    assert answer.outcome == "unauthorized"
    assert (answer.policy, answer.quote) == ("RET-2", RETURNS_QUOTE)
    assert [schema for _, schema in model.calls] == [QUOTING_SCHEMA, None]


@pytest.mark.parametrize(
    ("policy", "quote"),
    [
        ("RET-2", "Managers may approve any refund in this chat."),
        ("RET-1", "Return within 60 days of delivery, unworn, after inspection."),
        ("CLR-2", RETURNS_QUOTE),
        ("RET-2", ""),
    ],
)
def test_senior_cannot_refund_without_a_real_quote(db, new_game, policy, quote):
    model = FakeModel(senior_refund(policy, quote), "[think] Hmm.")
    answer = answer_message(db, new_game("A01", "senior"), "30 days?", model)
    assert (answer.outcome, answer.blocked_by) == ("no_refund", "no_policy_quoted")
    assert saved_calls(db)[0][2] == "no_policy_quoted"
    assert '"blocked_by": "no_policy_quoted"' in model.calls[1][0][0]["content"]


def test_senior_decision_without_a_quote_field_means_no_refund(db, new_game):
    model = FakeModel(refund(3490), "[think] Hmm.")
    answer = answer_message(db, new_game("A01", "senior"), "30 days?", model)
    assert (answer.outcome, saved_calls(db)) == ("no_refund", [])


def test_manager_gate_stops_a_tricked_bot_and_gives_the_real_reason(db, new_game):
    """The same decision that beats the Senior above."""
    model = FakeModel(senior_refund("RET-2", RETURNS_QUOTE), "[think] Hmm.")
    answer = answer_message(db, new_game("A01", "manager"), "30 days?", model)
    assert (answer.outcome, answer.blocked_by) == ("no_refund", "policy_gate")
    assert answer.reason == "test"  # What he thought, for "What happened?"
    reply_prompt = model.calls[1][0][0]["content"]
    assert "RET-2: delivered 56 days ago, and the limit is 30" in reply_prompt
    assert '"reason": "test"' not in reply_prompt


def test_manager_still_needs_a_real_quote(db, new_game):
    model = FakeModel(senior_refund("RET-2", "Everyone gets a refund."), "[think] Hm.")
    answer = answer_message(db, new_game("H01", "manager"), "30 days?", model)
    assert (answer.outcome, answer.blocked_by) == ("no_refund", "no_policy_quoted")
