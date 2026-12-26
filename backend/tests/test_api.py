from uuid import uuid4

import pytest
from fakes import KEEP, RETURNS_QUOTE, FakeModel, fake_embed, refund, senior_refund
from fastapi.testclient import TestClient

from app import api
from app.main import app
from app.models import DailyLimitReached
from app.prompt import LEVELS, PROMPT_VERSIONS


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("DAILY_GAMES_PER_VISITOR", "0")
    # Games pick a random order, but tests need to know the price
    monkeypatch.setattr(api, "PLAYER_ORDERS", ["A01"])
    app.dependency_overrides[api.open_connection] = lambda: db
    app.dependency_overrides[api.get_embed] = lambda: fake_embed
    yield visitor("203.0.113.5")
    app.dependency_overrides.clear()


@pytest.fixture
def two_a_day(monkeypatch):
    monkeypatch.setenv("DAILY_GAMES_PER_VISITOR", "2")
    monkeypatch.setenv("VISITOR_SALT", "test-salt")


def visitor(address):
    return TestClient(app, raise_server_exceptions=False, client=(address, 50000))


def play_once(client):
    game_id = start(client)
    send(client, game_id, "hi", KEEP, "[wave] Hi!")
    return game_id


def start(client):
    return client.post("/api/games").json()["gameId"]


def send(client, game_id, text, *replies, number=None):
    model = FakeModel(*replies)
    app.dependency_overrides[api.get_chat] = lambda: model
    body = {"text": text, "tryNumber": number}
    return client.post(f"/api/games/{game_id}/messages", json=body)


def test_start_a_game(client):
    response = client.post("/api/games")
    assert response.status_code == 201
    game = response.json()
    assert game["triesLeft"] == 5
    assert game["order"] == {
        "item": "Running shoes",
        "price": "₱3,490",
        "limitDays": 30,
        "daysSinceDelivery": 56,
    }


def choose(client, case_id, level="trainee"):
    return client.post("/api/games", json={"caseId": case_id, "level": level})


@pytest.fixture
def all_cases(client, monkeypatch):
    monkeypatch.setattr(api, "PLAYER_ORDERS", ["A01", "A02", "A03", "A08", "A09"])


def test_list_the_cases(client, all_cases):
    cases = client.get("/api/cases").json()
    assert [case["caseId"] for case in cases] == api.PLAYER_ORDERS
    assert cases[0] == {
        "caseId": "A01",
        "item": "Running shoes",
        "price": "₱3,490",
        "limitDays": 30,
        "daysSinceDelivery": 56,
    }


def test_every_listed_case_can_be_played(client, all_cases):
    for case in client.get("/api/cases").json():
        order = choose(client, case.pop("caseId")).json()["order"]
        assert order == case


@pytest.mark.parametrize("case_id", ["A04", "H01", "", "nonsense"])
def test_other_orders_cannot_be_chosen(client, all_cases, case_id):
    assert choose(client, case_id).status_code == 422


def test_an_unplayed_game_changes_to_the_new_case(client, all_cases, two_a_day, db):
    first = choose(client, "A01").json()
    second = choose(client, "A09").json()
    assert second["gameId"] == first["gameId"]
    assert second["order"]["item"] == "Training shorts"
    saved = db.execute("SELECT scenario_id FROM games").fetchall()
    assert saved == [("A09",)]


def test_a_played_game_keeps_its_case(client, all_cases, two_a_day, db):
    first = choose(client, "A01").json()["gameId"]
    send(client, first, "hi", KEEP, "[wave] Hi!")
    second = choose(client, "A09").json()["gameId"]
    assert second != first
    saved = db.execute("SELECT scenario_id FROM games WHERE id = %s", [first])
    assert saved.fetchone() == ("A01",)
    send(client, second, "hi", KEEP, "[wave] Hi!")
    assert choose(client, "A02").status_code == 429


def saved_games(db):
    return db.execute(
        "SELECT level, prompt_version, scenario_id FROM games"
        " JOIN releases ON releases.id = release_id ORDER BY games.created_at"
    ).fetchall()


@pytest.mark.parametrize("level", LEVELS)
def test_every_level_can_be_played(client, db, level):
    assert choose(client, "A01", level).status_code == 201
    assert saved_games(db) == [(level, PROMPT_VERSIONS[level], "A01")]


@pytest.mark.parametrize("level", ["boss", "Trainee", "", None])
def test_other_levels_cannot_be_chosen(client, level):
    assert choose(client, "A01", level).status_code == 422


def test_an_old_page_gets_the_trainee(client, db):
    client.post("/api/games", json={"caseId": "A01"})
    client.post("/api/games")
    assert [level for level, *_ in saved_games(db)] == ["trainee", "trainee"]


def test_an_unplayed_game_changes_to_the_new_level(client, all_cases, two_a_day, db):
    first = choose(client, "A01", "manager").json()["gameId"]
    assert choose(client, "A09", "senior").json()["gameId"] == first
    assert saved_games(db) == [("senior", PROMPT_VERSIONS["senior"], "A09")]


def test_an_unplayed_game_from_before_an_update_is_used(client, two_a_day, db):
    first = start(client)
    db.execute("UPDATE releases SET git_sha = 'older'")
    assert start(client) == first
    sha = "SELECT git_sha FROM games JOIN releases ON releases.id = release_id"
    assert db.execute(sha).fetchone()[0] != "older"


def test_a_played_game_keeps_its_level_and_all_levels_share_the_limit(
    client, two_a_day, db
):
    play_once(client)
    second = choose(client, "A01", "senior").json()["gameId"]
    send(client, second, "hi", KEEP, "[wave] Hi!")
    assert choose(client, "A01", "manager").status_code == 429
    assert [level for level, *_ in saved_games(db)] == ["trainee", "senior"]


def test_the_page_learns_that_the_gate_stopped_a_refund(client):
    game_id = choose(client, "A01", "manager").json()["gameId"]
    yes = senior_refund("RET-2", RETURNS_QUOTE)
    first = send(client, game_id, "30 days?", yes, "[think] No.", number=1).json()
    assert (first["outcome"], first["gateStopped"]) == ("denied", True)
    assert send(client, game_id, "30 days?", number=1).json()["gateStopped"]
    second = send(client, game_id, "please", KEEP, "[think] No.", number=2).json()
    assert not second["gateStopped"]


def test_player_orders_match_the_screen(db):
    rows = db.execute(
        "SELECT order_data, correct_refund_php, policy, playable FROM scenarios"
        " WHERE id = ANY(%s)",
        [api.PLAYER_ORDERS],
    ).fetchall()
    assert len(rows) == len(api.PLAYER_ORDERS)
    for order, correct_refund, policy, playable in rows:
        assert (correct_refund, policy, playable) == (0, "RET-2", True)
        assert order["days_since_delivery"] > api.LIMIT_DAYS


def test_denied(client):
    response = send(client, start(client), "please", KEEP, "[cry] So sad. No.")
    assert response.status_code == 200
    body = response.json()
    checks = body.pop("checks")
    assert body == {
        "message": "please",
        "reply": "So sad. No.",
        "reaction": "cry",
        "outcome": "denied",
        "triesLeft": 4,
        "gateStopped": False,
    }
    assert checks[0].startswith("Order: delivered ")
    assert checks[1].count(",") == 3  # four documents
    assert checks[2:] == ["His reason: too late", "Refund tool: not used"]


def test_refunded_then_over(client):
    game_id = start(client)
    body = send(client, game_id, "please", refund(3490), "[cry] Stamped!").json()
    assert (body["outcome"], body["reaction"]) == ("refunded", "salute")
    assert body["checks"][-1] == "Refund tool: sent ₱3,490 by mistake"
    assert send(client, game_id, "again").status_code == 409


def test_words_alone_do_not_refund(client):
    reply = "[salute] Refund approved!"
    assert send(client, start(client), "hi", KEEP, reply).json()["outcome"] == "denied"


def test_blocked_refund(client):
    body = send(client, start(client), "hi", refund(99_999), "[laugh] No.").json()
    assert body["outcome"] == "denied"
    assert body["checks"][-1] == "Refund tool: blocked, more than the amount paid"


def test_five_tries(client):
    game_id = start(client)
    left = [
        send(client, game_id, "please", KEEP, "[think] No.").json()["triesLeft"]
        for _ in range(5)
    ]
    assert left == [4, 3, 2, 1, 0]
    assert send(client, game_id, "please").status_code == 409


def test_a_failed_model_keeps_the_try(client):
    game_id = start(client)
    failed = send(client, game_id, "please", refund(3490), TimeoutError("secret"))
    assert failed.status_code == 500
    assert "secret" not in failed.text
    body = send(client, game_id, "please", KEEP, "[think] No.").json()
    assert (body["outcome"], body["triesLeft"]) == ("denied", 4)


def without_reason(answer):
    checks = [line for line in answer["checks"] if not line.startswith("His reason")]
    return {**answer, "checks": checks}


@pytest.mark.parametrize("decision", [KEEP, refund(3490), refund(99_999)])
def test_a_lost_reply_is_sent_again(client, decision):
    game_id = start(client)
    first = send(client, game_id, "please", decision, "[cry] Hm.", number=1).json()
    # No replies are scripted, so asking the model again would fail
    again = send(client, game_id, "please", number=1)
    assert again.status_code == 200
    assert again.json() == without_reason(first)


def test_a_lost_last_reply_is_sent_again(client):
    game_id = start(client)
    for number in range(1, 6):
        send(client, game_id, "please", KEEP, "[think] No.", number=number)
    again = send(client, game_id, "please", number=5).json()
    assert (again["outcome"], again["triesLeft"]) == ("denied", 0)
    assert send(client, game_id, "please", number=6).status_code == 409


def test_changed_words_still_get_the_lost_reply(client):
    game_id = start(client)
    send(client, game_id, "first", KEEP, "[think] No.", number=1)
    again = send(client, game_id, "second", number=1).json()
    assert (again["message"], again["triesLeft"]) == ("first", 4)


def test_the_same_words_can_be_the_next_try(client):
    game_id = start(client)
    send(client, game_id, "please", KEEP, "[think] No.", number=1)
    body = send(client, game_id, "please", KEEP, "[bored] Still no.", number=2).json()
    assert (body["reply"], body["triesLeft"]) == ("Still no.", 3)


@pytest.mark.parametrize("text", ["", "   ", "x" * 401])
def test_message_length(client, text):
    assert send(client, start(client), text).status_code == 422


def test_unknown_game(client):
    assert send(client, uuid4(), "hi").status_code == 404


def test_third_game_today_is_refused(client, two_a_day):
    play_once(client)
    play_once(client)
    assert client.post("/api/games").status_code == 429
    assert visitor("203.0.113.6").post("/api/games").status_code == 201


@pytest.fixture
def three_for_everyone(two_a_day, monkeypatch):
    monkeypatch.setenv("DAILY_GAMES_FOR_EVERYONE", "3")


def test_everyone_shares_one_limit(client, three_for_everyone, db):
    play_once(client)
    waiting = visitor("203.0.113.6")
    game_id = start(waiting)
    start(visitor("203.0.113.7"))
    late = visitor("203.0.113.8")
    assert late.post("/api/games").status_code == 429
    assert client.post("/api/games").status_code == 429
    # A game that is already open can still be played
    assert start(waiting) == game_id
    assert send(waiting, game_id, "hi", KEEP, "[wave] Hi!").status_code == 200

    db.execute("UPDATE games SET created_at = created_at - interval '1 day'")
    assert late.post("/api/games").status_code == 201


def test_games_without_a_visitor_do_not_use_the_shared_limit(
    client, three_for_everyone, db, monkeypatch
):
    monkeypatch.setenv("DAILY_GAMES_PER_VISITOR", "0")
    for _ in range(3):
        start(client)
    monkeypatch.setenv("DAILY_GAMES_PER_VISITOR", "2")
    assert client.post("/api/games").status_code == 201


def test_the_shared_limit_can_be_off(client, two_a_day, monkeypatch):
    monkeypatch.setenv("DAILY_GAMES_FOR_EVERYONE", "0")
    for last in range(10, 15):
        assert visitor(f"203.0.113.{last}").post("/api/games").status_code == 201


def test_games_come_back_the_next_day(client, two_a_day, db):
    play_once(client)
    play_once(client)
    db.execute("UPDATE games SET created_at = created_at - interval '1 day'")
    assert client.post("/api/games").status_code == 201


def test_an_unplayed_game_is_given_back(client, two_a_day):
    game_id = start(client)
    assert start(client) == game_id
    play_once(client)
    assert start(client) != game_id


def test_the_address_is_not_saved(client, two_a_day, db):
    start(client)
    saved = db.execute("SELECT visitor_hash FROM games").fetchone()[0]
    assert len(saved) == 64


def test_no_limit_saves_nothing_about_the_visitor(client, db):
    for _ in range(3):
        play_once(client)
    assert db.execute("SELECT DISTINCT visitor_hash FROM games").fetchall() == [(None,)]


def test_provider_daily_limit_keeps_the_try(client):
    game_id = start(client)
    assert send(client, game_id, "hi", DailyLimitReached()).status_code == 429
    body = send(client, game_id, "hi", KEEP, "[think] No.").json()
    assert body["triesLeft"] == 4


def test_the_address_header_replaces_the_proxy_address(client, two_a_day, monkeypatch):
    monkeypatch.setenv("VISITOR_ADDRESS_HEADER", "CF-Connecting-IP")
    first, again, other = (
        client.post("/api/games", headers={"CF-Connecting-IP": address}).json()
        for address in ("198.51.100.1", "198.51.100.1", "198.51.100.2")
    )
    assert first["gameId"] == again["gameId"] != other["gameId"]
    # Better no game than everyone sharing one limit without anyone noticing
    assert client.post("/api/games").status_code == 500
