import httpx2
import pytest

from app import models
from app.prompt import DECISION_SCHEMA

MESSAGES = [{"role": "user", "content": "hi"}]


@pytest.fixture
def sent(monkeypatch):
    """Replace the network with a canned response, and keep what was sent."""
    record = {}

    def fake_post(url, body, headers=None):
        record.update(url=url, body=body, headers=headers)
        return record["response"]

    monkeypatch.setattr(models, "post", fake_post)
    return record


def test_ollama(sent, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "ollama")
    sent["response"] = {
        "message": {"role": "assistant", "content": "hello"},
        "prompt_eval_count": 10,
        "eval_count": 4,
    }
    assert models.chat(MESSAGES, DECISION_SCHEMA) == models.ModelReply("hello", 10, 4)
    assert sent["url"] == models.OLLAMA_URL
    assert sent["body"]["format"] == DECISION_SCHEMA
    assert sent["body"]["options"]["num_ctx"] == 8192


def test_groq(sent, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    sent["response"] = {
        "choices": [{"message": {"role": "assistant", "content": "hello"}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 4},
    }
    assert models.chat(MESSAGES, DECISION_SCHEMA) == models.ModelReply("hello", 10, 4)
    assert sent["url"] == models.GROQ_URL
    assert sent["headers"] == {"Authorization": "Bearer fake-key"}
    assert sent["body"]["response_format"]["json_schema"]["schema"] == DECISION_SCHEMA


@pytest.mark.parametrize("name", ["ollama", "groq"])
def test_plain_replies_send_no_schema(sent, monkeypatch, name):
    monkeypatch.setenv("MODEL_PROVIDER", name)
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    sent["response"] = {
        "message": {"content": "hi"},
        "choices": [{"message": {"content": "hi"}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1},
    }
    models.chat(MESSAGES)
    assert not {"format", "response_format"} & set(sent["body"])


def test_unknown_provider_is_an_error(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "other")
    with pytest.raises(ValueError, match="MODEL_PROVIDER"):
        models.chat(MESSAGES)


@pytest.fixture
def answers(monkeypatch):
    """Give one canned answer per request, and record the waits instead of waiting."""
    queue, waits = [], []
    monkeypatch.setattr(models.httpx2, "post", lambda *args, **kwargs: queue.pop(0))
    monkeypatch.setattr(models.time, "sleep", waits.append)

    def add(status, headers=None):
        request = httpx2.Request("POST", "http://test")
        queue.append(httpx2.Response(status, headers=headers, json={}, request=request))

    return add, waits


def test_a_short_wait_is_waited_out(answers):
    add, waits = answers
    add(429, {"retry-after": "7"})
    add(200)
    assert models.post("http://test", {}) == {}
    assert waits == [7]


def test_it_tries_again_only_once(answers):
    add, _ = answers
    add(429, {"retry-after": "7"})
    add(429, {"retry-after": "7"})
    with pytest.raises(httpx2.HTTPStatusError):
        models.post("http://test", {})


def test_a_long_wait_means_the_daily_limit(answers):
    add, waits = answers
    add(429, {"retry-after": "900"})
    with pytest.raises(models.DailyLimitReached):
        models.post("http://test", {})
    assert waits == []
