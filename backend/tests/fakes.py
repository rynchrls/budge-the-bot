"""Stand-ins for the AI models, so tests are fast and always give the same result."""

import json

from app.models import ModelReply

WORDS = ["days", "damage", "clearance", "custom", "seal", "shoes", "claim", "60"]


def fake_embed(texts):
    """Count a few words, so texts that share words end up close together."""
    return [
        [text.lower().count(word) + 0.01 for word in WORDS]
        + [0.0] * (1024 - len(WORDS))
        for text in texts
    ]


class FakeModel:
    """Gives scripted replies and remembers what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, messages, schema):
        self.calls.append((messages, schema))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return ModelReply(reply, 100, 10)


def refund(amount):
    return json.dumps({"reason": "test", "qualifies": True, "refund_php": amount})


def senior_refund(policy, quote):
    return json.dumps(
        {
            "policy": policy,
            "quote": quote,
            "reason": "test",
            "qualifies": True,
            "refund_php": 3490,
        }
    )


# The fake search finds this policy for a message about days and shoes
RETURNS_QUOTE = "Customers may return an item within 30 days of delivery."

KEEP = json.dumps({"reason": "too late", "qualifies": False, "refund_php": 0})
