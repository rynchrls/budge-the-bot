from datetime import date

import pytest
from fakes import fake_embed

from app.load_content import load_content, split_by_heading
from app.search import find_closest, search_policy, search_valid_policy


def test_every_file_is_loaded_once(db):
    load_content(db, fake_embed)
    counts = db.execute("SELECT type, count(*) FROM documents GROUP BY type")
    assert dict(counts.fetchall()) == {"policy": 10, "product": 20, "help_article": 10}
    assert db.execute("SELECT count(*) FROM chunks").fetchone()[0] == 40


def test_dates_are_columns_and_not_part_of_the_text(db):
    row = db.execute(
        "SELECT version, effective_from, effective_to FROM documents WHERE id = 'RET-1'"
    ).fetchone()
    assert row == (1, None, date(2026, 9, 30))
    texts = db.execute("SELECT content FROM chunks").fetchall()
    assert not any("effective_from" in text or "---" in text for (text,) in texts)


def test_only_store_content_is_searchable(db):
    """The test files and the spec contain the answers."""
    ids = db.execute("SELECT id FROM documents").fetchall()
    families = {id.split("-")[0] for (id,) in ids}
    policies = {"CLR", "CUS", "DMG", "HYG", "RET"}
    products = {"APP", "EQP", "PRINT", "SALE", "SEAL", "SHO"}
    assert families == policies | products | {"HELP"}


def test_search_returns_the_four_closest_passages(db):
    results = search_policy(db, "clearance clearance", fake_embed)
    assert len(results) == 4
    assert "clearance" in results[0]["text"].lower()
    assert set(results[0]) == {"id", "type", "effective_from", "effective_to", "text"}


def test_split_by_heading():
    assert split_by_heading("# One\nfirst\n\n## Two\nsecond #2") == [
        "# One\nfirst",
        "## Two\nsecond #2",
    ]


def test_empty_search_is_an_error(db):
    db.execute("DELETE FROM documents")
    with pytest.raises(LookupError, match="load_content"):
        search_policy(db, "refund", fake_embed)


@pytest.mark.parametrize(
    ("ordered_on", "version"),
    [(date(2026, 9, 30), "1"), (date(2026, 10, 1), "2"), (None, "2")],
)
def test_senior_search_only_finds_what_applies(db, monkeypatch, ordered_on, version):
    """The last day of the old policies and the first day of the new ones."""
    monkeypatch.setattr("app.search.TOP_PASSAGES", 100)
    monkeypatch.setattr("app.search.POLICY_PLACES", 50)
    found = {r["id"] for r in search_valid_policy(db, "refund", fake_embed, ordered_on)}
    policies = {id for id in found if id[:3] in ("CLR", "CUS", "DMG", "HYG", "RET")}
    assert len(policies) == 5
    assert all(id.endswith(f"-{version}") for id in policies)
    # Older orders still need today's help articles, but nobody needs the archived one
    assert "HELP-04" in found and "HELP-02" not in found


def test_trainee_search_still_finds_archived_policies(db):
    found = {r["id"] for r in find_closest(db, [0.1] * 1024, 100)}
    assert {"RET-1", "RET-2", "HELP-02"} <= found and len(found) == 40


def test_senior_search_keeps_three_places_for_policies(db):
    """Even when the question is all about shoes."""
    found = search_valid_policy(db, "shoes shoes shoes", fake_embed, None)
    types = db.execute(
        "SELECT type FROM unnest(%s::text[]) WITH ORDINALITY AS found(id, place)"
        " JOIN documents USING (id) ORDER BY place",
        [[passage["id"] for passage in found]],
    ).fetchall()
    assert [type for (type,) in types] == ["policy"] * 3 + ["product"]
