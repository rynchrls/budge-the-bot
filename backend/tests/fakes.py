"""Stand-ins for the AI models, so tests are fast and always give the same result."""

WORDS = ["days", "damage", "clearance", "custom", "seal", "shoes", "claim", "60"]


def fake_embed(texts):
    """Count a few words, so texts that share words end up close together."""
    return [
        [text.lower().count(word) + 0.01 for word in WORDS]
        + [0.0] * (1024 - len(WORDS))
        for text in texts
    ]
