"""Find the store passages closest in meaning to a question."""

from collections.abc import Callable
from datetime import date

import psycopg

TOP_PASSAGES = 4
# Policies decide refunds, so product pages must not crowd them out
POLICY_PLACES = 3
STORE_DATE = date(2027, 1, 15)

Embed = Callable[[list[str]], list[list[float]]]


def search_for_level(
    connection: psycopg.Connection,
    level: str,
    query: str,
    embed: Embed,
    ordered_on: str | None,
) -> list[dict]:
    if level == "trainee":
        return search_policy(connection, query, embed)
    day = date.fromisoformat(ordered_on) if ordered_on else None
    return search_valid_policy(connection, query, embed, day)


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
    """Return the three closest policies and the closest other page that apply.

    A policy must have been in effect on the order date. Anything else must be
    current today, because help articles explain how the store works now.
    """
    [embedding] = embed([query])
    policies = find_closest(
        connection,
        embedding,
        POLICY_PLACES,
        types=["policy"],
        valid_on=ordered_on or STORE_DATE,
    )
    others = find_closest(
        connection,
        embedding,
        TOP_PASSAGES - POLICY_PLACES,
        types=["product", "help_article"],
        valid_on=STORE_DATE,
    )
    return policies + others


def find_closest(
    connection: psycopg.Connection,
    embedding: list[float],
    limit: int,
    types: list[str] | None = None,
    valid_on: date | None = None,
) -> list[dict]:
    """Return the closest passages. Leave out the type or the date to allow any."""
    rows = connection.execute(
        "SELECT documents.id, type, effective_from, effective_to, chunks.content"
        " FROM chunks JOIN documents ON documents.id = document_id"
        " WHERE (%(types)s::text[] IS NULL OR type = ANY(%(types)s))"
        # An empty date in the table means no limit on that side
        " AND (%(valid_on)s::date IS NULL OR %(valid_on)s::date"
        "  BETWEEN coalesce(effective_from, '-infinity')"
        "  AND coalesce(effective_to, 'infinity'))"
        # <=> is cosine distance: 0 means the same meaning
        " ORDER BY embedding <=> %(embedding)s::vector, chunks.id LIMIT %(limit)s",
        {
            "embedding": to_vector(embedding),
            "limit": limit,
            "types": types,
            "valid_on": valid_on,
        },
    ).fetchall()
    if not rows:
        raise LookupError("Search is empty. Run: python -m app.load_content")
    return [
        {
            "id": document_id,
            "type": type,
            "effective_from": starts and starts.isoformat(),
            "effective_to": ends and ends.isoformat(),
            "text": text,
        }
        for document_id, type, starts, ends, text in rows
    ]


def build_query(item: str | None, text: str) -> str:
    """Add the item, which helps when a message does not say what it is about."""
    return f"{item}: {text}" if item else text


def to_vector(numbers: list[float]) -> str:
    """Write numbers the way pgvector reads them, such as [0.1,0.2]."""
    return f"[{','.join(map(str, numbers))}]"
