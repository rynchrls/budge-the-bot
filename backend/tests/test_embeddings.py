import pytest

from app import embeddings


@pytest.fixture
def sent(monkeypatch):
    record = {}

    def fake_post(url, body, headers=None):
        record.update(url=url, body=body, headers=headers)
        return record["response"]

    monkeypatch.setattr(embeddings, "post", fake_post)
    return record


def test_ollama_is_the_default(sent, monkeypatch):
    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)
    sent["response"] = {"embeddings": [[1.0]]}
    assert embeddings.embed(["hi"]) == [[1.0]]
    assert sent["url"] == embeddings.OLLAMA_EMBED_URL


def test_cloudflare(sent, monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "cloudflare")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "my-account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "fake-token")
    sent["response"] = {"result": {"shape": [1, 1], "data": [[1.0]]}, "success": True}
    assert embeddings.embed(["hi"]) == [[1.0]]
    assert "/accounts/my-account/ai/run/@cf/baai/bge-m3" in sent["url"]
    assert sent["body"] == {"text": ["hi"]}
    assert sent["headers"] == {"Authorization": "Bearer fake-token"}


def test_unknown_provider(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "typo")
    with pytest.raises(ValueError, match="ollama, cloudflare"):
        embeddings.embed(["hi"])
