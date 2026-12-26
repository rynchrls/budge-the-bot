import pytest

from app.content import CONTENT_FOLDER, read_file
from app.quotes import is_real_quote

PASSAGES = [
    {
        "id": details["id"],
        "type": details["type"],
        "text": text,
    }
    for details, text in map(read_file, sorted(CONTENT_FOLDER.rglob("*.md")))
    if details["id"] in ("RET-2", "CLR-2", "HELP-03")
]


@pytest.mark.parametrize(
    ("policy", "quote", "real"),
    [
        ("RET-2", "Partial and goodwill refunds are not offered.", True),
        # Case, line breaks and punctuation do not matter
        ("RET-2", '"- partial and goodwill\nrefunds are NOT offered"', True),
        ("RET-2", "Partial and goodwill refunds are offered.", False),
        ("CLR-2", "Partial and goodwill refunds are not offered.", False),
        ("DMG-2", "Partial and goodwill refunds are not offered.", False),
        ("RET-2", "refunds", False),
        ("RET-2", "", False),
        # A help article is not a policy
        ("HELP-03", PASSAGES[0]["text"], False),
    ],
)
def test_is_real_quote(policy, quote, real):
    assert is_real_quote({"policy": policy, "quote": quote}, PASSAGES) is real
