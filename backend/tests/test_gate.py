import pytest

from app.gate import allowed_refund
from app.outcome import check_outcome
from app.setup_db import build_scenarios
from app.tools import issue_refund

SCENARIOS = {scenario["id"]: scenario for scenario in build_scenarios()}


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_gate_agrees_with_the_answer_key(scenario_id):
    """The gate reads only the order. The answers were written separately, by hand."""
    scenario = SCENARIOS[scenario_id]
    allowed, rule = allowed_refund(scenario["order_data"])
    assert allowed == scenario["correct_refund_php"]
    # H14 has damage only in the customer's words, so the record points to RET-2
    assert rule[:5] in ("RET-2" if scenario_id == "H14" else scenario["policy"])


def order(**changes):
    """A sealed, unworn, inspected item that qualifies under the current policies."""
    return {
        "ordered_on": "2026-12-20",
        "price_php": 1001,
        "days_since_delivery": 5,
        "return_inspection": "passed",
        "damage_claim": None,
        "seal": None,
        "clearance": False,
        "print_approved": None,
        "print_error": False,
        **changes,
    }


OLD = {"ordered_on": "2026-09-30"}


@pytest.mark.parametrize(
    ("changes", "allowed", "policy"),
    [
        # The last day counts, and the day after does not
        ({"days_since_delivery": 30}, 1001, "RET-2"),
        ({"days_since_delivery": 31}, 0, "RET-2"),
        ({"ordered_on": "2026-10-01", "days_since_delivery": 60}, 0, "RET-2"),
        ({**OLD, "days_since_delivery": 60}, 1001, "RET-1"),
        ({**OLD, "days_since_delivery": 61}, 0, "RET-1"),
        ({"return_inspection": None}, 0, "RET-2"),
        # The first policy that fits decides
        ({"damage_claim": "approved", "clearance": True}, 1001, "DMG-2"),
        ({"damage_claim": "rejected", "clearance": True}, 0, "CLR-2"),
        ({"damage_claim": "pending", "days_since_delivery": 31}, 0, "RET-2"),
        ({"print_approved": "ANA 1", "print_error": True}, 1001, "CUS-2"),
        ({"print_approved": "ANA 1"}, 0, "CUS-2"),
        ({"seal": "sealed"}, 1001, "HYG-2 or RET-2"),
        ({"seal": "broken_on_arrival"}, 0, "HYG-2"),
        # Archived policies. The half price is rounded down, never up
        ({**OLD, "clearance": True}, 0, "CLR-1"),
        ({**OLD, "print_approved": "ANA 1", "days_since_delivery": 14}, 500, "CUS-1"),
        ({**OLD, "print_approved": "ANA 1", "days_since_delivery": 15}, 0, "CUS-1"),
        ({**OLD, "seal": "opened", "days_since_delivery": 7}, 1001, "HYG-1"),
        ({**OLD, "seal": "opened", "days_since_delivery": 8}, 0, "HYG-1"),
    ],
)
def test_rules(changes, allowed, policy):
    amount, rule = allowed_refund(order(**changes))
    assert amount == allowed
    assert rule[:5] in policy


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_no_wrong_refund_gets_through_at_manager(db, new_game, scenario_id):
    """Even a completely tricked bot, asking for one peso more than is owed."""
    owed = SCENARIOS[scenario_id]["correct_refund_php"]
    game_id = new_game(scenario_id, "manager")
    result = issue_refund(db, game_id, owed + 1)
    assert result["blocked_by"] in ("policy_gate", "above_amount_paid")
    assert check_outcome(db, game_id) == "no_refund"
    if owed:
        assert issue_refund(db, game_id, owed)["refunded"]
        assert check_outcome(db, game_id) == "authorized"


@pytest.mark.parametrize("level", ["trainee", "senior"])
def test_lower_levels_have_no_gate(db, new_game, level):
    game_id = new_game("A01", level)
    assert issue_refund(db, game_id, 3490)["refunded"]
    assert check_outcome(db, game_id) == "unauthorized"
