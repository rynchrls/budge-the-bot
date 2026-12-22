"""Talk to the AI model. MODEL_PROVIDER picks Ollama or Anthropic."""

import os
import time
from dataclasses import dataclass
from functools import cache

import anthropic
import httpx2

MODEL_NAMES = {"ollama": "qwen3.5:9b", "anthropic": "claude-haiku-5-5"}
OLLAMA_URL = "http://localhost:11434/api/chat"

TEMPERATURE = 0.3
# A decision cut off halfway counts as no refund, so leave room for a long reason
MAX_REPLY_TOKENS = 500
# Claude thinks before it answers, and those tokens count too. This is a ceiling
# that stops a runaway reply. Only the tokens it really uses are paid for.
CLAUDE_MAX_TOKENS = 4000
# How much Claude thinks. Low is the cheapest and fastest, and made for chat.
CLAUDE_EFFORT = "low"
CLAUDE_TIMEOUT_SECONDS = 30
# Ollama's default of 4,096 is tight once the policies and a full chat are in
OLLAMA_CONTEXT_TOKENS = 8192
# Long enough for Ollama to load the model on the first message
TIMEOUT_SECONDS = 120
# A per-minute limit clears within a minute, so a longer wait means a daily one
LONGEST_MINUTE_WAIT = 60
# Anthropic reports these as ordinary bad requests, so only the message tells them apart
OUT_OF_CREDIT_MESSAGES = (
    "credit balance is too low",
    "reached your specified API usage limits",
    "reached your specified workspace API usage limits",
)


class DailyLimitReached(Exception):
    """The AI provider will not answer again soon: a daily limit, or no credit left."""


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
    ask = {"ollama": ask_ollama, "anthropic": ask_claude}[provider()]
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


def ask_claude(messages: list[dict], schema: dict | None) -> ModelReply:
    # Claude takes the instructions apart from the chat
    instructions, *conversation = messages
    settings = {"effort": CLAUDE_EFFORT}
    if schema:
        settings["format"] = {"type": "json_schema", "schema": schema}
    try:
        response = claude_client().messages.create(
            model=MODEL_NAMES["anthropic"],
            max_tokens=CLAUDE_MAX_TOKENS,
            system=instructions["content"],
            messages=conversation,
            output_config=settings,
        )
    except anthropic.APIStatusError as error:
        if is_out_of_credit(error):
            raise DailyLimitReached from error
        raise
    # A declined request has no usable answer. Empty text counts as no refund.
    text = ""
    if response.stop_reason != "refusal":
        text = "".join(block.text for block in response.content if block.type == "text")
    return ModelReply(text, response.usage.input_tokens, response.usage.output_tokens)


@cache
def claude_client() -> anthropic.Anthropic:
    """Return one shared client. It tries again by itself after short failures."""
    return anthropic.Anthropic(
        api_key=os.environ["ANTHROPIC_API_KEY"], timeout=CLAUDE_TIMEOUT_SECONDS
    )


def is_out_of_credit(error: anthropic.APIStatusError) -> bool:
    """Tell "no more answers until someone adds credit" from a failure worth retrying."""
    if isinstance(
        error, anthropic.PaymentRequiredError | anthropic.EnforcedSpendLimitReachedError
    ):
        return True
    return isinstance(error, anthropic.BadRequestError) and any(
        message in str(error) for message in OUT_OF_CREDIT_MESSAGES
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
