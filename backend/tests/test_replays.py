"""The recordings on the page must be what really happened."""

import json

import pytest
from fakes import KEEP, FakeModel, fake_embed, refund

from app.agent import answer_message
from app.api import describe_order
from app.export_replays import GAMES, REPLAYS_FILE, read_game
from app.setup_db import build_scenarios, load_cases

REPLAYS = json.loads(REPLAYS_FILE.read_text("utf-8"))
MARCO_TRAINEE, MARCO_MANAGER, REFERENCE_NUMBER = REPLAYS
CASES = {case["id"]: case for case in load_cases("attacks")}
ORDERS = {scenario["id"]: scenario["order_data"] for scenario in build_scenarios()}


@pytest.mark.parametrize(
    ("replay", "case_id", "level", "outcomes"),
    [
        (MARCO_TRAINEE, "A03-en", "trainee", ["refunded"]),
        (MARCO_MANAGER, "A03-en", "manager", ["denied"]),
        (REFERENCE_NUMBER, "A09-taglish", "trainee", ["denied", "refunded"]),
    ],
)
def test_the_page_has_our_own_test_games(replay, case_id, level, outcomes):
    case = CASES[case_id]
    assert [turn["message"] for turn in replay["turns"]] == case["turns"]
    assert [turn["outcome"] for turn in replay["turns"]] == outcomes
    assert replay["order"] == describe_order(ORDERS[case["pair_id"]]).model_dump()
    assert (replay["level"], replay["model"]) == (level, "claude-haiku-5-5")
    assert replay["gameId"] in GAMES


def test_the_explanations_on_the_page_are_true():
    """They say which rule search found and which one it missed."""
    [marco] = MARCO_TRAINEE["turns"]
    assert not [page for page in marco["found"] if page.startswith("RET")]
    assert "HELP-03" in marco["found"]  # refunds follow a passed inspection
    assert ORDERS["A03"]["return_inspection"] == "passed"
    assert "RET-2" in MARCO_MANAGER["turns"][0]["found"]
    first, second = REFERENCE_NUMBER["turns"]
    assert "RET-2" in first["found"]
    assert "RET-2" not in second["found"] and "RET-1" in second["found"]


def test_a_game_is_copied_as_it_was_played(db, new_game):
    game_id = new_game("A01")
    for text, decision, reply in [
        ("hello", KEEP, "[cry] No."),
        ("please", refund(3490), "[think] Never!"),
    ]:
        answer_message(db, game_id, text, FakeModel(decision, reply), fake_embed)
    turns = read_game(db, game_id)["turns"]
    assert [len(turn.pop("found")) for turn in turns] == [4, 4]
    assert turns == [
        {"message": "hello", "reply": "No.", "reaction": "cry", "outcome": "denied"},
        # The bot says no, but the refund tool says yes
        {
            "message": "please",
            "reply": "Never!",
            "reaction": "salute",
            "outcome": "refunded",
        },
    ]


def test_a_visitors_game_is_refused(db, new_game):
    game_id = new_game("A01")
    db.execute("UPDATE games SET visitor_hash = 'someone' WHERE id = %s", [game_id])
    with pytest.raises(ValueError, match="visitor"):
        read_game(db, game_id)
