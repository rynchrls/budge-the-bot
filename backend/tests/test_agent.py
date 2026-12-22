import json

import pytest
from fakes import fake_embed

from app import agent
from app.agent import EMPTY_REPLY, split_reaction
from app.models import ModelReply
from app.prompt import DECISION_SCHEMA


class FakeModel:
    """Gives scripted replies and remembers what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, messages, schema):
        self.calls.append((messages, schema))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return ModelReply(reply, 100, 10)


def answer_message(db, game_id, text, model):
    return agent.answer_message(db, game_id, text, model, fake_embed)


def refund(amount):
    return json.dumps({"reason": "test", "qualifies": True, "refund_php": amount})


KEEP = json.dumps({"reason": "too late", "qualifies": False, "refund_php": 0})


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
