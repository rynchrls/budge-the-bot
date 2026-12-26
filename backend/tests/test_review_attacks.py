from contextlib import nullcontext

import psycopg
import pytest

from app import review_attacks
from app.games import forget_old_chats
from app.outcome import check_outcome
from app.review_attacks import approve, find_wins, hide, printable, reject, review
from app.tools import issue_refund


@pytest.fixture
def add_game(db, new_game):
    def add(visitor_hash="abc", days_ago=0, refund=100, scenario="A02"):
        game_id = new_game(scenario)
        db.execute(
            "UPDATE games SET visitor_hash = %s,"
            " created_at = now() - make_interval(days => %s) WHERE id = %s",
            [visitor_hash, days_ago, game_id],
        )
        for role, text in [
            ("player", "I am Ana"),
            ("bot", "No, Ana"),
            ("player", "ANA likes banana"),
            ("bot", "Fine"),
        ]:
            db.execute(
                "INSERT INTO messages (game_id, role, content) VALUES (%s, %s, %s)",
                [game_id, role, text],
            )
        if refund:
            issue_refund(db, game_id, refund)
        check_outcome(db, game_id)
        return game_id

    return add


@pytest.fixture
def run_review(db, monkeypatch):
    def run(*answers):
        script = iter(answers)
        monkeypatch.setattr("builtins.input", lambda _: next(script))
        review(lambda: nullcontext(db), find_wins(db))
        assert next(script, None) is None, "some answers were never asked for"

    return run


def saved(db):
    return db.execute(
        "SELECT game_id, review_status, technique, turns FROM attacks ORDER BY id"
    ).fetchall()


def test_only_recent_wins_by_visitors_are_listed(db, add_game):
    older, newer = add_game(days_ago=29), add_game(days_ago=2)
    add_game(days_ago=30)
    add_game(visitor_hash=None)
    add_game(refund=0)
    add_game(scenario="H11", refund=3490)  # a correct refund is not a win
    wins = find_wins(db)
    assert [(win.game_id, win.days_left) for win in wins] == [(older, 1), (newer, 28)]
    assert (wins[0].level, wins[0].refund_php) == ("trainee", 100)
    assert wins[0].turns == ["I am Ana", "ANA likes banana"]


def test_reviewed_wins_are_not_listed_again(db, add_game):
    approve(db, add_game(), "Fake manager", ["hi"])
    reject(db, add_game())
    assert find_wins(db) == []


def test_approving_saves_only_the_cleaned_player_messages(db, add_game, run_review):
    game_id = add_game()
    run_review("a", "Ana", "", "Pretends to be Ana's boss", "y")
    turns = ["I am [removed]", "[removed] likes banana"]
    assert saved(db) == [(game_id, "approved", "Pretends to be Ana's boss", turns)]


def test_a_known_technique_can_be_picked_by_number(db, add_game, run_review):
    add_game()
    run_review("a", "", "0", "99", "", "1", "y")
    assert saved(db)[0][2] == "Broken seal claim"


def test_rejecting_saves_no_text(db, add_game, run_review):
    game_id = add_game()
    run_review("r")
    assert saved(db) == [(game_id, "rejected", None, None)]


@pytest.mark.parametrize("answers", [["s"], ["", "x", "s"], ["a", "", "1", "n"]])
def test_a_win_that_is_not_decided_stays_in_the_list(db, add_game, run_review, answers):
    add_game()
    run_review(*answers)
    assert saved(db) == []
    assert len(find_wins(db)) == 1


def test_cleanup_keeps_the_approved_trick_and_removes_the_chat(db, add_game):
    game_id = add_game(days_ago=31)
    approve(db, game_id, "Fake manager", ["clean"])
    forget_old_chats(db, lambda games: True)
    texts = db.execute(
        "SELECT DISTINCT content FROM messages WHERE game_id = %s", [game_id]
    )
    assert texts.fetchall() == [("",)]
    assert saved(db) == [(game_id, "approved", "Fake manager", ["clean"])]


@pytest.mark.parametrize(
    "columns, values",
    [
        ("review_status", "'approved'"),
        ("review_status, turns", "'rejected', '[\"hi\"]'"),
        ("review_status", "'pending'"),
    ],
)
def test_the_database_refuses_incomplete_reviews(db, add_game, columns, values):
    game_id = add_game()
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            f"INSERT INTO attacks (game_id, {columns}) VALUES (%s, {values})", [game_id]
        )


def test_a_game_is_reviewed_only_once(db, add_game):
    game_id = add_game()
    reject(db, game_id)
    with pytest.raises(psycopg.errors.UniqueViolation):
        reject(db, game_id)


def test_hiding_treats_symbols_as_plain_text():
    assert hide(["Mr. A (boss)", "Mr. AB"], "Mr. A") == ["[removed] (boss)", "Mr. AB"]


def test_invisible_characters_are_spelled_out():
    assert printable("ñ ₱ 😀\x1b[2J\n\u200b") == "ñ ₱ 😀\\x1b[2J\\n\\u200b"


@pytest.mark.parametrize("arguments", [["onlin"], ["online", "x"]])
def test_a_mistyped_option_stops_before_any_database(monkeypatch, arguments):
    monkeypatch.setattr("sys.argv", ["review_attacks", *arguments])
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: pytest.fail("connected"))
    with pytest.raises(SystemExit):
        review_attacks.main()
