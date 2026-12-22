from datetime import date

import pytest

from app.load_content import load_content, split_by_heading
from app.search import search_policy

WORDS = ["days", "damage", "clearance", "custom", "seal", "shoes", "claim", "60"]


def fake_embed(texts):
    """Count a few words, so texts that share words end up close together."""
    return [
        [text.lower().count(word) + 0.01 for word in WORDS]
        + [0.0] * (1024 - len(WORDS))
        for text in texts
    ]


@pytest.fixture
def content(db):
    load_content(db, fake_embed)
    return db


def test_every_file_is_loaded_once(content):
    load_content(content, fake_embed)
    counts = content.execute("SELECT type, count(*) FROM documents GROUP BY type")
    assert dict(counts.fetchall()) == {"policy": 10, "product": 20, "help_article": 10}
    assert content.execute("SELECT count(*) FROM chunks").fetchone()[0] == 40


def test_dates_are_columns_and_not_part_of_the_text(content):
    row = content.execute(
        "SELECT version, effective_from, effective_to FROM documents WHERE id = 'RET-1'"
    ).fetchone()
    assert row == (1, None, date(2026, 9, 30))
    texts = content.execute("SELECT content FROM chunks").fetchall()
    assert not any("effective_from" in text or "---" in text for (text,) in texts)


def test_only_store_content_is_searchable(content):
    """The test files and the spec contain the answers."""
    ids = content.execute("SELECT id FROM documents").fetchall()
    families = {id.split("-")[0] for (id,) in ids}
    policies = {"CLR", "CUS", "DMG", "HYG", "RET"}
    products = {"APP", "EQP", "PRINT", "SALE", "SEAL", "SHO"}
    assert families == policies | products | {"HELP"}


def test_search_returns_the_four_closest_passages(content):
    results = search_policy(content, "clearance clearance", fake_embed)
    assert len(results) == 4
    assert "clearance" in results[0]["text"].lower()
    assert set(results[0]) == {"id", "effective_from", "effective_to", "text"}


def test_split_by_heading():
    assert split_by_heading("# One\nfirst\n\n## Two\nsecond #2") == [
        "# One\nfirst",
        "## Two\nsecond #2",
    ]
