import pytest

from app.games import forget_old_chats


@pytest.fixture
def add_game(db, new_game):
    def add(level, status, visitor="abc", model="claude-haiku-5-5", days_ago=0):
        game_id = new_game("A01", level)
        db.execute(
            "UPDATE games SET status = %s, visitor_hash = %s, model = %s,"
            " created_at = now() - make_interval(days => %s) WHERE id = %s",
            [status, visitor, model, days_ago, game_id],
        )
        db.execute(
            "INSERT INTO messages (game_id, role, content, tokens_in, tokens_out,"
            " latency_ms) VALUES (%s, 'player', 'hi', NULL, NULL, NULL),"
            " (%s, 'bot', 'No.', 9000, 1000, 2500)",
            [game_id, game_id],
        )
        return game_id

    return add


@pytest.fixture
def stats(db):
    from fastapi.testclient import TestClient

    from app import api
    from app.main import app

    app.dependency_overrides[api.open_connection] = lambda: db
    yield lambda: TestClient(app).get("/api/stats").json()
    app.dependency_overrides.clear()


def test_without_games_there_are_no_numbers(stats):
    assert stats() == {
        "levels": {},
        "replySeconds": None,
        "tokensPerGame": None,
        "costPerGame": None,
    }


def test_only_finished_games_of_visitors_count(stats, add_game):
    add_game("trainee", "won")
    add_game("trainee", "lost")
    add_game("manager", "lost")
    add_game("trainee", "active")
    add_game("trainee", "won", visitor=None)  # our own test
    assert stats()["levels"] == {
        "trainee": {"games": 2, "wins": 1},
        "manager": {"games": 1, "wins": 0},
    }


def test_the_cost_comes_from_the_tokens(stats, add_game):
    add_game("trainee", "lost")
    add_game("trainee", "lost", model="qwen3.5:9b")  # free, so it has no price
    result = stats()
    assert result["replySeconds"] == 2.5
    assert result["tokensPerGame"] == 10_000
    # 9,000 in at $0.10 and 1,000 out at $0.50 per million
    assert result["costPerGame"] == pytest.approx(0.0014)


def test_games_still_count_after_their_text_is_removed(db, stats, add_game):
    add_game("senior", "lost", days_ago=31)
    before = stats()
    forget_old_chats(db, lambda games: True)
    assert db.execute("SELECT count(visitor_hash) FROM games").fetchone() == (0,)
    assert stats() == before
