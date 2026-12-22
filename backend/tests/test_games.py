from app.games import current_release, start_game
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
