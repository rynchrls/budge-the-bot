"""Find the store passages closest in meaning to a question."""

from collections.abc import Callable
from datetime import date

import psycopg

TOP_PASSAGES = 4
STORE_DATE = date(2027, 1, 15)

# An empty date means no limit on that side
VALID = """
    CASE type WHEN 'policy' THEN %(ordered_on)s::date ELSE %(today)s::date END
    BETWEEN coalesce(effective_from, '-infinity') AND coalesce(effective_to, 'infinity')
"""

Embed = Callable[[list[str]], list[list[float]]]


def search_policy(
    connection: psycopg.Connection, query: str, embed: Embed
) -> list[dict]:
    """Return the four closest passages with their IDs and dates.

    This is the Trainee's search. Archived policies are included on purpose, because
    finding the wrong one is a mistake he should be able to make.
    """
    [embedding] = embed([query])
    return find_closest(connection, embedding, TOP_PASSAGES)


def search_valid_policy(
    connection: psycopg.Connection, query: str, embed: Embed, ordered_on: date | None
) -> list[dict]:
    """Return the four closest passages, without the ones that do not apply.

    A policy must have been in effect on the order date. Anything else must be
    current today, because help articles explain how the store works now.
    """
    [embedding] = embed([query])
    return find_closest(
        connection,
        embedding,
        TOP_PASSAGES,
        VALID,
        {"ordered_on": ordered_on or STORE_DATE, "today": STORE_DATE},
    )


def find_closest(
    connection: psycopg.Connection,
    embedding: list[float],
    limit: int,
    condition: str = "true",
    values: dict | None = None,
) -> list[dict]:
    rows = connection.execute(
        "SELECT documents.id, effective_from, effective_to, chunks.content"
        " FROM chunks JOIN documents ON documents.id = document_id"
        f" WHERE {condition}"
        # <=> is cosine distance: 0 means the same meaning
        " ORDER BY embedding <=> %(embedding)s::vector, chunks.id LIMIT %(limit)s",
        {"embedding": to_vector(embedding), "limit": limit, **(values or {})},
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
