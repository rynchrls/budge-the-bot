from app.games import start_game
from app.prompt import PROMPT_VERSION


def test_games_from_one_version_share_a_release(db):
    first = start_game(db, "A01", "baseline", "fake", "english")
    second = start_game(db, None, "baseline", "fake")
    rows = db.execute(
        "SELECT DISTINCT release_id FROM games WHERE id IN (%s, %s)", [first, second]
    ).fetchall()
    assert len(rows) == 1
    assert db.execute("SELECT prompt_version FROM releases").fetchall() == [
        (PROMPT_VERSION,)
    ]
