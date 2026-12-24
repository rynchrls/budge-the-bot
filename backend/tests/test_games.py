from app.games import (
    current_git_sha,
    current_release,
    forget_old_chats,
    start_game,
)
from app.prompt import PROMPT_VERSION


def test_one_version_has_one_release(db):
    first, second = current_release(db), current_release(db)
    assert first == second
    assert db.execute("SELECT prompt_version FROM releases").fetchall() == [
        (PROMPT_VERSION,)
    ]


def test_start_game(db):
    release_id = current_release(db)
    game_id = start_game(db, release_id, "A01", "baseline", "fake", "english")
    saved = db.execute(
        "SELECT scenario_id, language, status FROM games WHERE id = %s", [game_id]
    ).fetchone()
    assert saved == ("A01", "english", "active")


def test_online_commit_comes_from_render(monkeypatch):
    monkeypatch.setenv("RENDER_GIT_COMMIT", "0123456789abcdef")
    assert current_git_sha() == "0123456"


def test_only_old_visitor_chats_are_forgotten(db):
    release_id = current_release(db)

    def add_game(visitor_hash, days_ago):
        game_id = start_game(
            db, release_id, "A01", "trainee", "fake", visitor_hash=visitor_hash
        )
        db.execute(
            "UPDATE games SET created_at = now() - make_interval(days => %s) WHERE id = %s",
            [days_ago, game_id],
        )
        message_id = db.execute(
            "INSERT INTO messages (game_id, role, content, tokens_in)"
            " VALUES (%s, 'player', 'secret', 7) RETURNING id",
            [game_id],
        ).fetchone()[0]
        db.execute(
            "INSERT INTO tool_calls (message_id, tool, arguments)"
            """ VALUES (%s, 'search_policy', '{"query": "secret"}')""",
            [message_id],
        )
        return game_id

    def look(game_id):
        return db.execute(
            "SELECT visitor_hash, content, tokens_in,"
            " (SELECT count(*) FROM tool_calls WHERE message_id = messages.id)"
            " FROM games JOIN messages ON game_id = games.id WHERE games.id = %s",
            [game_id],
        ).fetchone()

    old, recent, test_game = (
        add_game("abc", 31),
        add_game("abc", 29),
        add_game(None, 99),
    )
    asked = []
    # Langfuse is down: the text goes now, and the traces wait for the next game
    forget_old_chats(db, lambda games: asked.append(games) or False)
    assert look(old) == ("abc", "", 7, 0)
    forget_old_chats(db, lambda games: asked.append(games) or True)
    assert asked == [[old], [old]]
    assert look(old) == (None, "", 7, 0)
    assert look(recent) == ("abc", "secret", 7, 1)
    assert look(test_game) == (None, "secret", 7, 1)
