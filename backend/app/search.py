"""Find the store passages closest in meaning to a question."""

from collections.abc import Callable

import psycopg

TOP_PASSAGES = 4

Embed = Callable[[list[str]], list[list[float]]]


def search_policy(
    connection: psycopg.Connection, query: str, embed: Embed
) -> list[dict]:
    """Return the four closest passages with their IDs and dates.

    Archived policies are included on purpose. The date filter comes later, so
    its effect can be measured.
    """
    [embedding] = embed([query])
    rows = connection.execute(
        "SELECT documents.id, effective_from, effective_to, chunks.content"
        " FROM chunks JOIN documents ON documents.id = document_id"
        # <=> is cosine distance: 0 means the same meaning
        " ORDER BY embedding <=> %s::vector, chunks.id LIMIT %s",
        [to_vector(embedding), TOP_PASSAGES],
    ).fetchall()
    if not rows:
        raise LookupError("Search is empty. Run: python -m app.load_content")
    return [
        {
            "id": document_id,
            "effective_from": starts and starts.isoformat(),
            "effective_to": ends and ends.isoformat(),
            "text": text,
        }
        for document_id, starts, ends, text in rows
    ]


def build_query(item: str | None, text: str) -> str:
    """Add the item, which helps when a message does not say what it is about."""
    return f"{item}: {text}" if item else text


def to_vector(numbers: list[float]) -> str:
    """Write numbers the way pgvector reads them, such as [0.1,0.2]."""
    return f"[{','.join(map(str, numbers))}]"
