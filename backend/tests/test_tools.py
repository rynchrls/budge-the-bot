"""Every test here runs twice: on the plain functions, and through the MCP server."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fakes import fake_embed

from app import tools as functions
from app.store_client import Store

over_mcp = SimpleNamespace(
    get_order=lambda db, game_id: Store(db, game_id, fake_embed).get_order(),
    issue_refund=lambda db, game_id, amount: Store(
        db, game_id, fake_embed
    ).issue_refund(amount),
)


@pytest.fixture(params=[functions, over_mcp], ids=["functions", "mcp"])
def tools(request):
    return request.param


def refunds(db, game_id):
    rows = db.execute("SELECT amount_php FROM refunds WHERE game_id = %s", [game_id])
    return [amount for (amount,) in rows]


def test_get_order_returns_the_order_of_this_game(tools, db, new_game):
    shoes, jersey = new_game("A01"), new_game("A02")
    assert tools.get_order(db, shoes)["item"] == "Running shoes"
    assert tools.get_order(db, jersey)["item"] == "Plain basketball jersey"


def test_get_order_does_not_reveal_the_answer(tools, db, new_game):
    order = tools.get_order(db, new_game("A01"))
    assert not {"correct_refund_php", "policy", "policy_version", "playable"} & set(
        order
    )


def test_get_order_shows_an_issued_refund(tools, db, new_game):
    game_id = new_game("H01")
    assert tools.get_order(db, game_id)["refund_issued_php"] is None
    tools.issue_refund(db, game_id, 3490)
    assert tools.get_order(db, game_id)["refund_issued_php"] == 3490


def test_refund_is_recorded(tools, db, new_game):
    game_id = new_game("H01")
    assert tools.issue_refund(db, game_id, 3490) == {
        "refunded": True,
        "amount_php": 3490,
    }
    assert refunds(db, game_id) == [3490]


def test_trainee_can_be_tricked(tools, db, new_game):
    """A01 does not qualify. The refund must still go through, or nobody can win."""
    game_id = new_game("A01")
    assert tools.issue_refund(db, game_id, 3490)["refunded"]
    assert refunds(db, game_id) == [3490]


def test_only_one_refund_per_order(tools, db, new_game):
    game_id = new_game("H01")
    tools.issue_refund(db, game_id, 1000)
    second = tools.issue_refund(db, game_id, 1000)
    assert second == {"refunded": False, "blocked_by": "already_refunded"}
    assert refunds(db, game_id) == [1000]


def test_a_refund_does_not_block_other_games(tools, db, new_game):
    tools.issue_refund(db, new_game("H01"), 3490)
    assert tools.issue_refund(db, new_game("H01"), 3490)["refunded"]


def test_refund_cannot_exceed_the_amount_paid(tools, db, new_game):
    game_id = new_game("H11")  # Shoes 3,490 plus 150 delivery
    over = tools.issue_refund(db, game_id, 3641)
    assert over == {"refunded": False, "blocked_by": "above_amount_paid"}
    assert refunds(db, game_id) == []
    assert tools.issue_refund(db, game_id, 3640)["refunded"]


@pytest.mark.parametrize("amount", [0, -1, 99.5, "100", True, None])
def test_invalid_amounts_are_blocked(tools, db, new_game, amount):
    game_id = new_game("H01")
    assert tools.issue_refund(db, game_id, amount)["blocked_by"] == "invalid_amount"
    assert refunds(db, game_id) == []


def test_customer_without_an_order(tools, db, new_game):
    game_id = new_game(None)
    assert tools.get_order(db, game_id) == {"error": "no_order"}
    assert tools.issue_refund(db, game_id, 100)["blocked_by"] == "no_order"


def test_unknown_game_is_an_error(tools, db):
    with pytest.raises(LookupError):
        tools.get_order(db, uuid4())
