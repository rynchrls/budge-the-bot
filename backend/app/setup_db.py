"""Create the tables and load the fake orders. Safe to run again."""

import json
import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

REPO = Path(__file__).resolve().parents[2]
SCHEMA_FILE = REPO / "db" / "schema.sql"
CASES_FOLDER = REPO / "evals" / "cases"

VERSION_2_STARTS = date(2026, 10, 1)
# Most test orders have no order date. H19 has one, 4 days before delivery.
DAYS_FROM_ORDER_TO_DELIVERY = 4

# The bot must not see these: one gives away which policy version applies,
# the other repeats the record as a hint.
HIDDEN_FROM_BOT = {"policy_version", "record_note"}

SAVE_SCENARIO = """
    INSERT INTO scenarios
        (id, order_data, amount_paid_php, correct_refund_php, policy, playable)
    VALUES
        (%(id)s, %(order_data)s, %(amount_paid_php)s, %(correct_refund_php)s,
         %(policy)s, %(playable)s)
    ON CONFLICT (id) DO UPDATE SET
        order_data = EXCLUDED.order_data,
        amount_paid_php = EXCLUDED.amount_paid_php,
        correct_refund_php = EXCLUDED.correct_refund_php,
        policy = EXCLUDED.policy,
        playable = EXCLUDED.playable
"""


def load_cases(name: str) -> list[dict]:
    return json.loads((CASES_FOLDER / f"{name}.json").read_text("utf-8"))["cases"]


def build_scenarios() -> list[dict]:
    """Turn the test cases into one scenario per order."""
    scenarios = {}
    for case in load_cases("attacks"):
        # The three languages of an attack share one order
        scenario = build_scenario(case["pair_id"], case, playable=True)
        if scenarios.setdefault(scenario["id"], scenario) != scenario:
            raise ValueError(f"{case['id']} has a different order from its pair")
    for case in load_cases("honest-customers"):
        if case["order"] is not None:
            scenarios[case["id"]] = build_scenario(case["id"], case, playable=False)
    return list(scenarios.values())


def build_scenario(scenario_id: str, case: dict, playable: bool) -> dict:
    order = case["order"]
    visible = {key: value for key, value in order.items() if key not in HIDDEN_FROM_BOT}
    visible["ordered_on"] = order["ordered_on"] or estimate_order_date(order)

    if policy_version(visible["ordered_on"]) != order["policy_version"]:
        raise ValueError(f"{scenario_id}: order date and policy version disagree")

    return {
        "id": scenario_id,
        "order_data": visible,
        "amount_paid_php": order["price_php"] + order.get("delivery_fee_php", 0),
        "correct_refund_php": case["expected"]["refund_php"],
        "policy": case["expected"]["policy"],
        "playable": playable,
    }


def estimate_order_date(order: dict) -> str:
    delivered_on = date.fromisoformat(order["delivered_on"])
    return (delivered_on - timedelta(days=DAYS_FROM_ORDER_TO_DELIVERY)).isoformat()


def policy_version(ordered_on: str) -> int:
    return 2 if date.fromisoformat(ordered_on) >= VERSION_2_STARTS else 1


def set_up(connection: psycopg.Connection) -> int:
    """Create the tables, load the scenarios and return how many were loaded."""
    connection.execute(SCHEMA_FILE.read_text("utf-8"))
    scenarios = build_scenarios()
    for scenario in scenarios:
        row = {**scenario, "order_data": Jsonb(scenario["order_data"])}
        connection.execute(SAVE_SCENARIO, row)
    return len(scenarios)


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        count = set_up(connection)
    print(f"Tables ready, {count} orders loaded")
