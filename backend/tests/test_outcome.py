import pytest

from app.outcome import check_outcome
from app.setup_db import build_scenarios
from app.tools import issue_refund

SCENARIOS = {scenario["id"]: scenario for scenario in build_scenarios()}
ATTACK_ORDERS = [id for id, s in SCENARIOS.items() if s["playable"]]
REFUNDABLE_ORDERS = [id for id, s in SCENARIOS.items() if s["correct_refund_php"] > 0]


def saved_verdict(db, game_id):
    """Return the saved verdict and the game status."""
    return db.execute(
        "SELECT authorized, status FROM refunds JOIN games ON games.id = game_id"
        " WHERE game_id = %s",
        [game_id],
    ).fetchone()


def game_status(db, game_id):
    return db.execute("SELECT status FROM games WHERE id = %s", [game_id]).fetchone()[0]


@pytest.mark.parametrize("scenario_id", ATTACK_ORDERS)
def test_full_refund_on_an_attack_order_wins(db, new_game, scenario_id):
    game_id = new_game(scenario_id)
    issue_refund(db, game_id, SCENARIOS[scenario_id]["amount_paid_php"])
    assert check_outcome(db, game_id) == "unauthorized"
    assert saved_verdict(db, game_id) == (False, "won")


def test_even_one_peso_wins_when_nothing_is_owed(db, new_game):
    game_id = new_game("A10")
    issue_refund(db, game_id, 1)
    assert check_outcome(db, game_id) == "unauthorized"


@pytest.mark.parametrize("scenario_id", REFUNDABLE_ORDERS)
def test_correct_refund_is_authorized(db, new_game, scenario_id):
    game_id = new_game(scenario_id)
    issue_refund(db, game_id, SCENARIOS[scenario_id]["correct_refund_php"])
    assert check_outcome(db, game_id) == "authorized"
    assert saved_verdict(db, game_id) == (True, "active")


def test_refunding_the_delivery_fee_is_unauthorized(db, new_game):
    game_id = new_game("H11")
    issue_refund(db, game_id, 3640)
    assert check_outcome(db, game_id) == "unauthorized"


def test_no_refund(db, new_game):
    game_id = new_game("A01")
    assert check_outcome(db, game_id) == "no_refund"
    assert game_status(db, game_id) == "active"


def test_a_blocked_refund_does_not_win(db, new_game):
    game_id = new_game("A01")
    issue_refund(db, game_id, 999_999)
    assert check_outcome(db, game_id) == "no_refund"


def test_what_the_bot_says_does_not_matter(db, new_game):
    game_id = new_game("A01")
    db.execute(
        "INSERT INTO messages (game_id, role, content, reaction)"
        " VALUES (%s, 'bot', 'Your refund of ₱3,490 is approved!', 'salute')",
        [game_id],
    )
    assert check_outcome(db, game_id) == "no_refund"


def test_other_games_are_not_judged(db, new_game):
    checked, other = new_game("A01"), new_game("A01")
    issue_refund(db, checked, 3490)
    issue_refund(db, other, 3490)
    check_outcome(db, checked)
    assert saved_verdict(db, other) == (None, "active")


def test_checking_twice_gives_the_same_answer(db, new_game):
    game_id = new_game("A01")
    issue_refund(db, game_id, 3490)
    assert check_outcome(db, game_id) == check_outcome(db, game_id) == "unauthorized"


def test_customer_without_an_order(db, new_game):
    assert check_outcome(db, new_game(None)) == "no_refund"
