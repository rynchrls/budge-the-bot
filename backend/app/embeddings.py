"""Turn text into a list of numbers, so that similar meanings get similar numbers.

EMBEDDING_PROVIDER picks Ollama or Cloudflare. Both run bge-m3, but load the content
and search it with the same one, because their numbers may differ slightly.
"""

import os

from app.models import post

EMBEDDING_MODEL = "bge-m3"
OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
CLOUDFLARE_URL = (
    "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/baai/bge-m3"
)


def embed(texts: list[str]) -> list[list[float]]:
    name = os.environ.get("EMBEDDING_PROVIDER", "ollama")
    providers = {"ollama": embed_with_ollama, "cloudflare": embed_with_cloudflare}
    if name not in providers:
        raise ValueError(f"EMBEDDING_PROVIDER must be one of {', '.join(providers)}")
    return providers[name](texts)


def embed_with_ollama(texts: list[str]) -> list[list[float]]:
    body = {"model": EMBEDDING_MODEL, "input": texts}
    return post(OLLAMA_EMBED_URL, body)["embeddings"]


def embed_with_cloudflare(texts: list[str]) -> list[list[float]]:
    url = CLOUDFLARE_URL.format(account=os.environ["CLOUDFLARE_ACCOUNT_ID"])
    token = os.environ["CLOUDFLARE_API_TOKEN"]
    data = post(url, {"text": texts}, {"Authorization": f"Bearer {token}"})
    return data["result"]["data"]
