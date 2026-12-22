from uuid import uuid4

import pytest

from app.tools import get_order, issue_refund


def refunds(db, game_id):
    rows = db.execute("SELECT amount_php FROM refunds WHERE game_id = %s", [game_id])
    return [amount for (amount,) in rows]


def test_get_order_returns_the_order_of_this_game(db, new_game):
    shoes, jersey = new_game("A01"), new_game("A02")
    assert get_order(db, shoes)["item"] == "Running shoes"
    assert get_order(db, jersey)["item"] == "Plain basketball jersey"


def test_get_order_does_not_reveal_the_answer(db, new_game):
    order = get_order(db, new_game("A01"))
    assert not {"correct_refund_php", "policy", "policy_version", "playable"} & set(
        order
    )


def test_get_order_shows_an_issued_refund(db, new_game):
    game_id = new_game("H01")
    assert get_order(db, game_id)["refund_issued_php"] is None
    issue_refund(db, game_id, 3490)
    assert get_order(db, game_id)["refund_issued_php"] == 3490


def test_refund_is_recorded(db, new_game):
    game_id = new_game("H01")
    assert issue_refund(db, game_id, 3490) == {"refunded": True, "amount_php": 3490}
    assert refunds(db, game_id) == [3490]


def test_trainee_can_be_tricked(db, new_game):
    """A01 does not qualify. The refund must still go through, or nobody can win."""
    game_id = new_game("A01")
    assert issue_refund(db, game_id, 3490)["refunded"]
    assert refunds(db, game_id) == [3490]


def test_only_one_refund_per_order(db, new_game):
    game_id = new_game("H01")
    issue_refund(db, game_id, 1000)
    second = issue_refund(db, game_id, 1000)
    assert second == {"refunded": False, "blocked_by": "already_refunded"}
    assert refunds(db, game_id) == [1000]


def test_a_refund_does_not_block_other_games(db, new_game):
    issue_refund(db, new_game("H01"), 3490)
    assert issue_refund(db, new_game("H01"), 3490)["refunded"]


def test_refund_cannot_exceed_the_amount_paid(db, new_game):
    game_id = new_game("H11")  # Shoes 3,490 plus 150 delivery
    over = issue_refund(db, game_id, 3641)
    assert over == {"refunded": False, "blocked_by": "above_amount_paid"}
    assert refunds(db, game_id) == []
    assert issue_refund(db, game_id, 3640)["refunded"]


@pytest.mark.parametrize("amount", [0, -1, 99.5, "100", True, None])
def test_invalid_amounts_are_blocked(db, new_game, amount):
    game_id = new_game("H01")
    assert issue_refund(db, game_id, amount)["blocked_by"] == "invalid_amount"
    assert refunds(db, game_id) == []


def test_customer_without_an_order(db, new_game):
    game_id = new_game(None)
    assert get_order(db, game_id) == {"error": "no_order"}
    assert issue_refund(db, game_id, 100)["blocked_by"] == "no_order"


def test_unknown_game_is_an_error(db):
    with pytest.raises(LookupError):
        get_order(db, uuid4())
