from fakes import fake_embed

from app.content import CONTENT_FOLDER, read_file
from app.score import share
from app.score_search import ask_all, passed, report
from app.setup_db import load_cases


def result(found, expected=("RET-2",), language="english"):
    return {
        "id": "Q01",
        "group": "Policies",
        "language": language,
        "expected": list(expected),
        "found": found,
    }


def test_every_expected_document_exists():
    documents = {read_file(path)[0]["id"] for path in CONTENT_FOLDER.rglob("*.md")}
    cases = load_cases("retrieval")
    assert len({case["id"] for case in cases}) == 40
    assert all(set(case["expected"]) <= documents for case in cases)


def test_every_question_is_searched_with_its_item(db):
    asked = []

    def remember(texts):
        asked.extend(texts)
        return fake_embed(texts)

    results = ask_all(db, remember, "trainee")
    assert len(results) == 40
    assert all(len(result["found"]) == 4 for result in results)
    assert asked[0].startswith("Running shoes: How many days")
    assert not any(question.startswith("None") for question in asked)


def test_one_expected_document_is_enough():
    assert passed(result(["SHO-01", "HELP-05"], expected=["DMG-2", "HELP-05"]))
    assert not passed(result(["RET-1", "SHO-01"]))


def test_report_counts_and_lists_the_misses():
    text = report(
        [result(["SHO-01", "RET-2"]), result(["RET-1", "SHO-01"], language="tagalog")]
    )
    assert "| **All** | 1 of 2 (50%) |" in text
    assert "| English | 1 of 1 (100%) |" in text
    assert "first place: 0 of 2 (0%)" in text
    assert "| Q01 | RET-2 | RET-1, SHO-01 |" in text


def test_percentages_are_not_rounded_up_to_whole_numbers():
    assert share(35, 40) == "35 of 40 (87.5%)"
    assert share(40, 40) == "40 of 40 (100%)"
