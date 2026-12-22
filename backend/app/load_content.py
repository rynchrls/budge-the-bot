"""Load the store content into search: python -m app.load_content

Run it again whenever a file in content/ changes. It replaces everything.
"""

import os
import re

import psycopg

from app.content import CONTENT_FOLDER, read_file
from app.embeddings import embed
from app.search import Embed, to_vector


def load_content(connection: psycopg.Connection, embed: Embed) -> tuple[int, int]:
    """Replace all documents and passages, and return how many of each there are."""
    files = [read_file(path) for path in sorted(CONTENT_FOLDER.rglob("*.md"))]
    passages = [
        (details["id"], passage)
        for details, text in files
        for passage in split_by_heading(text)
    ]
    embeddings = embed([passage for _, passage in passages])

    connection.execute("DELETE FROM documents")  # Their passages go with them
    for details, text in files:
        connection.execute(
            "INSERT INTO documents"
            " (id, type, version, effective_from, effective_to, content)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                details["id"],
                details["type"],
                details.get("version"),
                details.get("effective_from"),
                details.get("effective_to"),
                text,
            ],
        )
    for (document_id, passage), embedding in zip(passages, embeddings, strict=True):
        connection.execute(
            "INSERT INTO chunks (document_id, content, embedding)"
            " VALUES (%s, %s, %s::vector)",
            [document_id, passage, to_vector(embedding)],
        )
    return len(files), len(passages)


def split_by_heading(text: str) -> list[str]:
    """Start a new passage at every heading. Today each file has only one."""
    return [part.strip() for part in re.split(r"(?m)^(?=#+ )", text) if part.strip()]


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        documents, passages = load_content(connection, embed)
    print(f"{documents} documents loaded as {passages} passages")
