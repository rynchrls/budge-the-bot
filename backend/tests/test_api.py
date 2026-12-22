from uuid import uuid4

import pytest
from fakes import KEEP, FakeModel, fake_embed, refund
from fastapi.testclient import TestClient

from app import api
from app.main import app


@pytest.fixture
def client(db):
    app.dependency_overrides[api.open_connection] = lambda: db
    app.dependency_overrides[api.get_embed] = lambda: fake_embed
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def start(client):
    return client.post("/api/games").json()["gameId"]


def send(client, game_id, text, *replies):
    model = FakeModel(*replies)
    app.dependency_overrides[api.get_chat] = lambda: model
    return client.post(f"/api/games/{game_id}/messages", json={"text": text})


def test_start_a_game(client, monkeypatch):
    monkeypatch.setattr(api, "PLAYER_ORDERS", ["A01"])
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
        assert "shoes" in order["item"]


def test_denied(client):
    response = send(client, start(client), "please", KEEP, "[cry] So sad. No.")
    assert response.status_code == 200
    body = response.json()
    checks = body.pop("checks")
    assert body == {
        "reply": "So sad. No.",
        "reaction": "cry",
        "outcome": "denied",
        "triesLeft": 4,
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


@pytest.mark.parametrize("text", ["", "   ", "x" * 401])
def test_message_length(client, text):
    assert send(client, start(client), text).status_code == 422


def test_unknown_game(client):
    assert send(client, uuid4(), "hi").status_code == 404
