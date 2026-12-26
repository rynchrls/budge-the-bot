"""Check that the bot really quoted a policy, instead of making one up."""

import re

# A few words, such as "a refund", appear in many policies and prove nothing
SHORTEST_QUOTE = 20


def is_real_quote(decision: dict, passages: list[dict]) -> bool:
    """Return whether the quote is in the policy he named, among those search found.

    His search only finds policies that apply on the order date, so an archived one
    fails here too. This does not check whether the order qualifies. A Senior who
    quotes the right policy and misreads it can still be tricked. The gate is for that.
    """
    quote = simplify(str(decision["quote"]))
    texts = [
        simplify(passage["text"])
        for passage in passages
        if passage["type"] == "policy" and passage["id"] == decision["policy"]
    ]
    return len(quote) >= SHORTEST_QUOTE and any(quote in text for text in texts)


def simplify(text: str) -> str:
    """Keep only letters, numbers and single spaces, so punctuation cannot matter."""
    return " ".join(re.findall(r"\w+", text.lower()))
