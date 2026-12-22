import json

import anthropic
import httpx2
import pytest

from app import models
from app.prompt import DECISION_SCHEMA

MESSAGES = [
    {"role": "system", "content": "You are Budge."},
    {"role": "user", "content": "hi"},
]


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


def test_plain_replies_send_no_schema(sent, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "ollama")
    sent["response"] = {"message": {"content": "hi"}}
    models.chat(MESSAGES)
    assert "format" not in sent["body"]


@pytest.fixture
def claude(monkeypatch):
    """Run the real SDK against canned answers, and keep the requests it sends."""
    monkeypatch.setenv("MODEL_PROVIDER", "anthropic")
    queue, requests = [], []

    def answer(request):
        requests.append(json.loads(request.content))
        status, body = queue.pop(0)
        return httpx2.Response(status, json=body)

    network = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(answer))
    client = anthropic.Anthropic(api_key="fake", http_client=network, max_retries=0)
    monkeypatch.setattr(models, "claude_client", lambda: client)
    return queue, requests


def claude_message(*content, stop_reason="end_turn"):
    return 200, {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": list(content),
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 4},
    }


def claude_error(status, kind, message, **details):
    error = {"type": kind, "message": message, "details": details or None}
    return status, {"type": "error", "error": error}


def test_claude(claude):
    queue, requests = claude
    thinking = {"type": "thinking", "thinking": "", "signature": "abc"}
    queue.append(claude_message(thinking, {"type": "text", "text": "hello"}))
    assert models.chat(MESSAGES, DECISION_SCHEMA) == models.ModelReply("hello", 10, 4)
    assert requests == [
        {
            "model": "claude-haiku-5-5",
            "max_tokens": 4000,
            "system": "You are Budge.",
            "messages": [{"role": "user", "content": "hi"}],
            "output_config": {
                "effort": "low",
                "format": {"type": "json_schema", "schema": DECISION_SCHEMA},
            },
        }
    ]


def test_claude_plain_replies_send_no_schema(claude):
    queue, requests = claude
    queue.append(claude_message({"type": "text", "text": "hi"}))
    models.chat(MESSAGES)
    assert requests[0]["output_config"] == {"effort": "low"}


def test_claude_declining_gives_no_text(claude):
    queue, _ = claude
    half_an_answer = {"type": "text", "text": '{"qualifies": true'}
    queue.append(claude_message(half_an_answer, stop_reason="refusal"))
    assert models.chat(MESSAGES, DECISION_SCHEMA).text == ""


@pytest.mark.parametrize(
    "error",
    [
        claude_error(
            400,
            "invalid_request_error",
            "Your credit balance is too low to access the Anthropic API.",
        ),
        claude_error(
            400,
            "invalid_request_error",
            "You have reached your specified API usage limits.",
        ),
        claude_error(
            400,
            "invalid_request_error",
            "You have reached your specified workspace API usage limits.",
        ),
        claude_error(402, "billing_error", "Check your payment details."),
        claude_error(
            429,
            "rate_limit_error",
            "You have reached your API usage limits:",
            error_code="enforced_spend_limit_reached",
        ),
    ],
)
def test_claude_without_credit_closes_the_game(claude, error):
    queue, _ = claude
    queue.append(error)
    with pytest.raises(models.DailyLimitReached):
        models.chat(MESSAGES)


@pytest.mark.parametrize(
    "error",
    [
        claude_error(400, "invalid_request_error", "max_tokens: must be positive"),
        claude_error(401, "authentication_error", "invalid x-api-key"),
        claude_error(429, "rate_limit_error", "Too many requests this minute"),
        claude_error(529, "overloaded_error", "Overloaded"),
    ],
)
def test_other_claude_errors_are_not_a_limit(claude, error):
    queue, _ = claude
    queue.append(error)
    with pytest.raises(anthropic.APIStatusError):
        models.chat(MESSAGES)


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
