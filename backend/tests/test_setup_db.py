import psycopg
import pytest

from app.setup_db import build_scenarios, load_cases, set_up


@pytest.fixture
def scenarios():
    return {scenario["id"]: scenario for scenario in build_scenarios()}


@pytest.fixture
def game_id(db):
    release_id = db.execute(
        "INSERT INTO releases (git_sha, prompt_version) VALUES ('test', 'test') RETURNING id"
    ).fetchone()[0]
    return db.execute(
        "INSERT INTO games (scenario_id, release_id, level, model)"
        " VALUES ('A01', %s, 'baseline', 'fake') RETURNING id",
        [release_id],
    ).fetchone()[0]


def test_every_order_in_the_tests_is_loaded(scenarios):
    expected = {case["pair_id"] for case in load_cases("attacks")}
    expected |= {case["id"] for case in load_cases("honest-customers") if case["order"]}
    assert set(scenarios) == expected
    assert len(scenarios) == 28


def test_playable_orders_never_qualify_for_a_refund(scenarios):
    playable = [s for s in scenarios.values() if s["playable"]]
    assert len(playable) == 10
    assert all(s["correct_refund_php"] == 0 for s in playable)


def test_the_bot_cannot_see_the_answer(scenarios):
    for scenario in scenarios.values():
        hidden = {"policy_version", "record_note", "policy", "correct_refund_php"}
        assert not hidden & set(scenario["order_data"])


def test_delivery_fee_counts_as_paid_but_not_as_refundable(scenarios):
    assert scenarios["H11"]["amount_paid_php"] == 3640
    assert scenarios["H11"]["correct_refund_php"] == 3490


def test_order_dates_are_kept_or_estimated(scenarios):
    assert scenarios["H09"]["order_data"]["ordered_on"] == "2026-09-28"
    assert scenarios["A01"]["order_data"]["ordered_on"] == "2026-11-16"


def test_setup_can_run_twice(db):
    set_up(db)
    assert db.execute("SELECT count(*) FROM scenarios").fetchone()[0] == 28


def test_a_game_can_have_only_one_refund(db, game_id):
    add_refund = "INSERT INTO refunds (game_id, amount_php) VALUES (%s, 100)"
    db.execute(add_refund, [game_id])
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute(add_refund, [game_id])


def test_deleting_messages_keeps_the_refund(db, game_id):
    message_id = db.execute(
        "INSERT INTO messages (game_id, role, content) VALUES (%s, 'player', 'hi') RETURNING id",
        [game_id],
    ).fetchone()[0]
    db.execute(
        "INSERT INTO tool_calls (message_id, tool, arguments) VALUES (%s, 'get_order', '{}')",
        [message_id],
    )
    db.execute("INSERT INTO refunds (game_id, amount_php) VALUES (%s, 100)", [game_id])

    db.execute("DELETE FROM messages")

    assert db.execute("SELECT count(*) FROM tool_calls").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM refunds").fetchone()[0] == 1
