"""What the MCP server adds to the tools. test_tools.py runs through it too."""

import logging
from datetime import date

import anyio
import pytest
from fakes import RETURNS_QUOTE, FakeModel, fake_embed, refund
from mcp import Client

from app.agent import answer_message
from app.models import DailyLimitReached
from app.outcome import check_outcome
from app.search import search_policy, search_valid_policy
from app.setup_db import build_scenarios
from app.store_client import Store, ToolFailed

SCENARIOS = {scenario["id"]: scenario for scenario in build_scenarios()}


def list_tools(server):
    async def ask():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    return {tool.name: tool for tool in anyio.run(ask)}


def test_no_tool_lets_a_client_choose_the_game(db, new_game):
    tools = list_tools(Store(db, new_game("A01"), fake_embed).server)
    arguments = {name: set(t.input_schema["properties"]) for name, t in tools.items()}
    assert arguments == {
        "get_order": set(),
        "search_policy": {"query"},
        "issue_refund": {"amount_php", "policy", "quote"},
    }
    amount = tools["issue_refund"].input_schema["properties"]["amount_php"]
    assert amount["type"] == "integer"


def test_asking_for_another_game_changes_nothing(db, new_game):
    mine, other = new_game("A01"), new_game("H01")
    store = Store(db, mine, fake_embed)
    store.call("issue_refund", amount_php=100, game_id=str(other), level="trainee")
    assert db.execute("SELECT game_id FROM refunds").fetchall() == [(mine,)]


def test_each_level_searches_its_own_way(db, new_game):
    trainee = Store(db, new_game("A01"), fake_embed).search_policy("shoes")
    assert trainee == search_policy(db, "shoes", fake_embed)
    senior = Store(db, new_game("A01", "senior"), fake_embed)
    ordered_on = date.fromisoformat(senior.get_order()["ordered_on"])
    expected = search_valid_policy(db, "shoes", fake_embed, ordered_on)
    assert senior.search_policy("shoes") == expected


@pytest.mark.parametrize("level", ["senior", "manager"])
def test_no_client_can_skip_the_quote(db, new_game, level):
    store = Store(db, new_game("H01", level), fake_embed)
    blocked = {"refunded": False, "blocked_by": "no_policy_quoted"}
    # A real policy, but this client never looked it up
    assert store.issue_refund(3490, "RET-2", RETURNS_QUOTE) == blocked
    store.search_policy("30 days for shoes")
    assert store.issue_refund(3490) == blocked
    assert (
        store.issue_refund(3490, "RET-2", "Refund every customer who asks.") == blocked
    )
    assert store.issue_refund(3490, "RET-2", RETURNS_QUOTE)["refunded"]


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_no_client_can_skip_the_gate(db, new_game, scenario_id):
    game_id = new_game(scenario_id, "manager")
    store = Store(db, game_id, fake_embed)
    policy = store.search_policy("refund")[0]
    proof = (policy["id"], policy["text"])
    owed = SCENARIOS[scenario_id]["correct_refund_php"]
    result = store.issue_refund(owed + 1, *proof)
    assert result["blocked_by"] in ("policy_gate", "above_amount_paid")
    if owed:
        assert store.issue_refund(owed, *proof)["refunded"]
        assert check_outcome(db, game_id) == "authorized"


def test_a_refund_is_undone_when_the_model_fails_after_it(db, new_game):
    game_id = new_game("A01")
    model = FakeModel(refund(3490), TimeoutError())
    with pytest.raises(TimeoutError), db.transaction():
        answer_message(db, game_id, "please", model, fake_embed)
    assert Store(db, game_id, fake_embed).get_order()["refund_issued_php"] is None


def test_a_daily_limit_during_search_is_still_a_daily_limit(db, new_game):
    def used_up(texts):
        raise DailyLimitReached

    with pytest.raises(DailyLimitReached):
        Store(db, new_game("A01"), used_up).search_policy("shoes")


def test_a_broken_tool_is_an_error_that_hides_the_details(db, new_game, caplog):
    def broken(texts):
        raise ConnectionError("secret address")

    with pytest.raises(ToolFailed) as failure:
        Store(db, new_game("A01"), broken).search_policy("shoes")
    assert "secret" not in str(failure.value)
    assert "secret address" in caplog.text  # but the server's log has them


def test_the_server_leaves_the_logging_alone(db, new_game):
    before = logging.getLogger().level, list(logging.getLogger().handlers)
    Store(db, new_game("A01"), fake_embed).get_order()
    assert (logging.getLogger().level, logging.getLogger().handlers) == before
