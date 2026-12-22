"""Talk to the AI model. MODEL_PROVIDER picks Ollama or Groq."""

import os
import time
from dataclasses import dataclass

import httpx2

MODEL_NAMES = {"ollama": "qwen3.5:9b", "groq": "openai/gpt-oss-120b"}
OLLAMA_URL = "http://localhost:11434/api/chat"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

TEMPERATURE = 0.3
# A decision cut off halfway counts as no refund, so leave room for a long reason
MAX_REPLY_TOKENS = 500
# The Groq model thinks before it answers, and those tokens count too
GROQ_THINKING_TOKENS = 700
# Ollama's default of 4,096 is tight once the policies and a full chat are in
OLLAMA_CONTEXT_TOKENS = 8192
# Long enough for Ollama to load the model on the first message
TIMEOUT_SECONDS = 120
# Groq does not say which limit was hit. A per-minute limit clears within a minute,
# so a longer wait means the daily one.
LONGEST_MINUTE_WAIT = 60


class DailyLimitReached(Exception):
    """The AI provider will not answer again soon."""


@dataclass
class ModelReply:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0


def provider() -> str:
    name = os.environ.get("MODEL_PROVIDER", "ollama")
    if name not in MODEL_NAMES:
        raise ValueError(f"MODEL_PROVIDER must be one of {', '.join(MODEL_NAMES)}")
    return name


def model_name() -> str:
    return MODEL_NAMES[provider()]


def chat(messages: list[dict], schema: dict | None = None) -> ModelReply:
    """Send the chat to the model. With a schema, the reply is JSON that matches it."""
    ask = {"ollama": ask_ollama, "groq": ask_groq}[provider()]
    return ask(messages, schema)


def ask_ollama(messages: list[dict], schema: dict | None) -> ModelReply:
    body = {
        "model": MODEL_NAMES["ollama"],
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "temperature": TEMPERATURE,
            "num_predict": MAX_REPLY_TOKENS,
            "num_ctx": OLLAMA_CONTEXT_TOKENS,
        },
    }
    if schema:
        body["format"] = schema
    data = post(OLLAMA_URL, body)
    return ModelReply(
        data["message"]["content"],
        data.get("prompt_eval_count", 0),
        data.get("eval_count", 0),
    )


def ask_groq(messages: list[dict], schema: dict | None) -> ModelReply:
    body = {
        "model": MODEL_NAMES["groq"],
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_completion_tokens": MAX_REPLY_TOKENS + GROQ_THINKING_TOKENS,
        "reasoning_effort": "low",
    }
    if schema:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "decision", "strict": True, "schema": schema},
        }
    key = os.environ["GROQ_API_KEY"]
    data = post(GROQ_URL, body, {"Authorization": f"Bearer {key}"})
    return ModelReply(
        data["choices"][0]["message"]["content"] or "",
        data["usage"]["prompt_tokens"],
        data["usage"]["completion_tokens"],
    )


def post(url: str, body: dict, headers: dict | None = None) -> dict:
    """Send a request. If the provider asks for a short wait, wait and try once more."""
    response = httpx2.post(url, json=body, headers=headers, timeout=TIMEOUT_SECONDS)
    if response.status_code == 429:
        wait = float(response.headers.get("retry-after", 0))
        if wait > LONGEST_MINUTE_WAIT:
            raise DailyLimitReached
        time.sleep(wait)
        response = httpx2.post(url, json=body, headers=headers, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()
