"""Turn text into a list of numbers, so that similar meanings get similar numbers."""

from app.models import post

EMBEDDING_MODEL = "bge-m3"
OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"


def embed(texts: list[str]) -> list[list[float]]:
    body = {"model": EMBEDDING_MODEL, "input": texts}
    return post(OLLAMA_EMBED_URL, body)["embeddings"]
