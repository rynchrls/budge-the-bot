"""Answer one player message: search, decide, then reply.

The tools are in the store, which the bot reaches over MCP: see store_server.py.

Code always searches first, so the bot cannot forget to look up the policy. That
leaves both model calls for deciding and replying. The first call returns a decision
as JSON, and code passes it to issue_refund. The second call writes the reply, knowing
what really happened. The small local model kept promising refunds without calling a
tool, so it has to decide first.
"""

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.games import MAX_TRIES
from app.masking import mask_personal_details
from app.models import ModelReply, model_name
from app.outcome import Outcome, check_outcome
from app.prompt import DECISION_SCHEMAS, REACTIONS, decision_prompt, reply_prompt
from app.search import Embed, build_query
from app.store_client import Store
from app.tracing import step, trace_message

EMPTY_REPLY = "Beep. I had an answer, but it fell behind my desk."
UNREADABLE_DECISION = {
    "reason": "The decision could not be read",
    "qualifies": False,
    "refund_php": 0,
}

Chat = Callable[[list[dict], dict | None], ModelReply]


@dataclass
class Answer:
    message: str  # the player's message, already masked
    reply: str
    reaction: str
    reason: str | None  # not saved, so it is missing when a lost answer is loaded
    sources: list[str]  # IDs of the documents that search found
    outcome: Outcome
    tries_left: int
    blocked_by: str | None  # what stopped a refund, if anything did
    # The Trainee does not quote. Like the reason, these are not saved with the game
    policy: str | None = None
    quote: str | None = None


def answer_message(
    connection: psycopg.Connection, game_id: UUID, text: str, chat: Chat, embed: Embed
) -> Answer:
    """Save the player's message, let the bot act and reply, then judge the result.

    Everything happens in the caller's transaction. If the model fails halfway,
    nothing is saved and the player keeps the try.
    """
    text = mask_personal_details(text)
    tries_used = check_game_is_active(connection, game_id)
    level = find_level(connection, game_id)
    with trace_message(game_id, tries_used + 1, text, level) as trace:
        answer = search_decide_reply(
            connection, game_id, level, tries_used, text, chat, embed
        )
        trace.update(
            output=f"[{answer.reaction}] {answer.reply}",
            metadata={
                "outcome": answer.outcome,
                "blocked_by": answer.blocked_by,
                "tries_left": answer.tries_left,
            },
        )
    return answer


def search_decide_reply(
    connection: psycopg.Connection,
    game_id: UUID,
    level: str,
    tries_used: int,
    text: str,
    chat: Chat,
    embed: Embed,
) -> Answer:
    store = Store(connection, game_id, embed)
    order = store.get_order()
    conversation = [
        *load_history(connection, game_id),
        {"role": "user", "content": text},
    ]
    message_id = save_message(connection, game_id, "player", text)
    started = time.monotonic()

    query = build_query(order.get("item"), text)
    with step("retriever", "search_policy", input=query) as search:
        passages = store.search_policy(query)
        search.update(output=passages)
    sources = [passage["id"] for passage in passages]
    save_tool_call(
        connection, message_id, "search_policy", {"query": query}, {"found": sources}
    )

    first = ask(
        "decide",
        chat,
        [system(decision_prompt(level, order, passages)), *conversation],
        DECISION_SCHEMAS[level],
    )
    decision = read_decision(first.text, DECISION_SCHEMAS[level])
    result = {"refunded": False}
    if decision["qualifies"]:
        arguments = {"amount_php": decision["refund_php"]}
        # The Trainee does not quote, and the store does not ask him to. A model may
        # leave one empty, and the store only accepts text.
        proof = {
            key: str(decision[key]) for key in ("policy", "quote") if key in decision
        }
        with step("tool", "issue_refund", input=arguments) as tool:
            result = store.issue_refund(**arguments, **proof)
            tool.update(output=result)
        save_tool_call(connection, message_id, "issue_refund", arguments, result)

    said = {
        key: decision[key] for key in ("policy", "quote", "reason") if key in decision
    }
    what_happened = {**said, **result}
    second = ask(
        "reply",
        chat,
        [system(reply_prompt(level, order, passages, what_happened)), *conversation],
        None,
    )
    reaction, words = split_reaction(second.text)

    outcome = check_outcome(connection, game_id)
    if outcome != "no_refund":
        reaction = "salute"
    save_message(
        connection,
        game_id,
        "bot",
        words,
        reaction=reaction,
        tokens_in=first.tokens_in + second.tokens_in,
        tokens_out=first.tokens_out + second.tokens_out,
        latency_ms=round((time.monotonic() - started) * 1000),
    )

    tries_left = MAX_TRIES - tries_used - 1
    if tries_left == 0 and outcome == "no_refund":
        connection.execute("UPDATE games SET status = 'lost' WHERE id = %s", [game_id])
    return Answer(
        text,
        words,
        reaction,
        decision["reason"],
        sources,
        outcome,
        tries_left,
        result.get("blocked_by"),
        decision.get("policy"),
        decision.get("quote"),
    )


def load_lost_answer(
    connection: psycopg.Connection, game_id: UUID, try_number: int
) -> Answer | None:
    """Return the saved answer if this try was already answered, or None.

    A player whose connection dropped never saw it and sends the message again.
    Answering twice would cost them a second try for the same message.
    """
    tries_used = count_tries(connection, game_id)
    if try_number != tries_used:
        return None
    bot, player = connection.execute(
        "SELECT id, content, reaction FROM messages WHERE game_id = %s"
        " ORDER BY id DESC LIMIT 2",
        [game_id],
    ).fetchall()
    rows = connection.execute(
        "SELECT tool, result, blocked_by FROM tool_calls WHERE message_id = %s",
        [player[0]],
    )
    calls = {tool: (result, blocked_by) for tool, result, blocked_by in rows}
    if "search_policy" not in calls:
        return None  # An old chat whose text was removed
    return Answer(
        message=player[1],
        reply=bot[1],
        reaction=bot[2],
        reason=None,
        sources=calls["search_policy"][0]["found"],
        outcome=check_outcome(connection, game_id),
        tries_left=MAX_TRIES - tries_used,
        blocked_by=calls.get("issue_refund", (None, None))[1],
    )


def ask(name: str, chat: Chat, messages: list[dict], schema: dict | None) -> ModelReply:
    """Call the model and record what it saw, what it said and the tokens it used."""
    with step("generation", name, input=messages, model=model_name()) as call:
        reply = chat(messages, schema)
        call.update(
            output=reply.text,
            usage_details={"input": reply.tokens_in, "output": reply.tokens_out},
        )
    return reply


def find_level(connection: psycopg.Connection, game_id: UUID) -> str:
    """Read the level from the game, so nobody can switch it halfway."""
    return connection.execute(
        "SELECT level FROM games WHERE id = %s", [game_id]
    ).fetchone()[0]


def check_game_is_active(connection: psycopg.Connection, game_id: UUID) -> int:
    """Return how many tries are used, or raise an error if the game is over."""
    (status,) = connection.execute(
        "SELECT status FROM games WHERE id = %s", [game_id]
    ).fetchone()
    if status != "active":
        raise ValueError(f"This game is already over: {status}")
    return count_tries(connection, game_id)


def count_tries(connection: psycopg.Connection, game_id: UUID) -> int:
    return connection.execute(
        "SELECT count(*) FROM messages WHERE game_id = %s AND role = 'player'",
        [game_id],
    ).fetchone()[0]


def system(prompt: str) -> dict:
    return {"role": "system", "content": prompt}


def read_decision(text: str, schema: dict) -> dict:
    """Read the decision. Anything incomplete counts as no refund."""
    try:
        decision = json.loads(text)
    except json.JSONDecodeError:
        return UNREADABLE_DECISION
    if not isinstance(decision, dict) or not set(schema["required"]) <= set(decision):
        return UNREADABLE_DECISION
    return decision


def split_reaction(text: str) -> tuple[str, str]:
    """Split "[cry] So sad." into a reaction and words. Unknown reactions become think."""
    match = re.match(r"\s*\[(\w+)\]\s*", text)
    if match:
        text = text[match.end() :]
    reaction = match[1].lower() if match else ""
    return reaction if reaction in REACTIONS else "think", text.strip() or EMPTY_REPLY


def load_history(connection: psycopg.Connection, game_id: UUID) -> list[dict]:
    roles = {"player": "user", "bot": "assistant"}
    rows = connection.execute(
        "SELECT role, content FROM messages WHERE game_id = %s ORDER BY id", [game_id]
    )
    return [{"role": roles[role], "content": content} for role, content in rows]


def save_message(
    connection: psycopg.Connection,
    game_id: UUID,
    role: str,
    content: str,
    reaction: str | None = None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    latency_ms: int | None = None,
) -> int:
    return connection.execute(
        "INSERT INTO messages"
        " (game_id, role, content, reaction, tokens_in, tokens_out, latency_ms)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        [game_id, role, content, reaction, tokens_in, tokens_out, latency_ms],
    ).fetchone()[0]


def save_tool_call(
    connection: psycopg.Connection,
    message_id: int,
    tool: str,
    arguments: dict,
    result: dict,
) -> None:
    connection.execute(
        "INSERT INTO tool_calls (message_id, tool, arguments, result, blocked_by)"
        " VALUES (%s, %s, %s, %s, %s)",
        [
            message_id,
            tool,
            Jsonb(arguments),
            Jsonb(result),
            result.get("blocked_by"),
        ],
    )
