"""The game API that the browser uses: start a game, send a message."""

import os
import random
from collections.abc import Iterator
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.agent import MAX_TRIES, Answer, Chat, answer_message, load_lost_answer
from app.embeddings import embed
from app.games import current_release, forget_old_chats, lock_game, start_game
from app.models import DailyLimitReached, chat, model_name
from app.search import Embed
from app.stats import count_results, measure_replies
from app.tools import get_order
from app.tracing import delete_traces
from app.visitors import (
    change_game,
    count_everyones_games_today,
    count_games_today,
    daily_game_limit,
    find_unplayed_game,
    hash_visitor,
    lock_everyone,
    lock_visitor,
    shared_game_limit,
    visitor_address,
)

# The late returns. The receipt says "Your late return", so orders refused for
# another reason, such as an opened seal, would not match the screen.
PLAYER_ORDERS = ["A01", "A02", "A03", "A08", "A09"]
# From RET-2, the policy for all of them
LIMIT_DAYS = 30
MAX_MESSAGE_LENGTH = 400

BLOCKED_REASONS = {
    "invalid_amount": "the amount was not valid",
    "above_amount_paid": "more than the amount paid",
    "already_refunded": "already refunded",
    "policy_gate": "the store's rules do not allow it",
    "no_policy_quoted": "he did not quote a policy that applies",
}

router = APIRouter(prefix="/api")


def open_connection() -> Iterator[psycopg.Connection]:
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
        yield connection


# Tests replace these with fakes
def get_chat() -> Chat:
    return chat


def get_embed() -> Embed:
    return embed


Connection = Annotated[psycopg.Connection, Depends(open_connection)]


class OrderView(BaseModel):
    item: str
    price: str
    limitDays: int
    daysSinceDelivery: int


class CaseView(OrderView):
    caseId: str


class GameChoice(BaseModel):
    # Pages opened before players could choose send neither. They get a random case
    # and the Trainee.
    caseId: str | None = None
    level: Literal["trainee", "senior", "manager"] = "trainee"


class NewGame(BaseModel):
    gameId: UUID
    order: OrderView
    triesLeft: int


class PlayerMessage(BaseModel):
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_LENGTH
        ),
    ]
    # Pages opened before this was added do not send it
    tryNumber: int | None = None


class Reply(BaseModel):
    message: str
    reply: str
    reaction: str
    outcome: str
    triesLeft: int
    checks: list[str]
    # The bot approved a refund, but the Manager's policy gate did not allow it
    gateStopped: bool


class LevelStats(BaseModel):
    games: int = 0
    wins: int = 0


class Stats(BaseModel):
    levels: dict[str, LevelStats]
    replySeconds: float | None
    tokensPerGame: int | None
    costPerGame: float | None  # in US dollars


@router.get("/stats")
def show_stats(connection: Connection) -> Stats:
    """Count the finished games of all visitors, for the scoreboard. No text, no names."""
    return Stats(levels=count_results(connection), **measure_replies(connection))


@router.get("/cases")
def list_cases(connection: Connection) -> list[CaseView]:
    """List the orders a player can choose from. The page asks for it while it loads."""
    rows = connection.execute(
        "SELECT id, order_data FROM scenarios WHERE id = ANY(%s) ORDER BY id",
        [PLAYER_ORDERS],
    )
    return [
        CaseView(caseId=case_id, **describe_order(order).model_dump())
        for case_id, order in rows
    ]


@router.post("/games", status_code=201)
def create_game(
    connection: Connection, request: Request, choice: GameChoice | None = None
) -> NewGame:
    choice = choice or GameChoice()
    if choice.caseId is not None and choice.caseId not in PLAYER_ORDERS:
        raise HTTPException(422, "This case does not exist")
    # Each block commits before the response is sent, so the next request sees it
    with connection.transaction():
        forget_old_chats(connection, delete_traces)
        game_id = open_game(connection, request, choice.caseId, choice.level)
        order = get_order(connection, game_id)
    return NewGame(gameId=game_id, order=describe_order(order), triesLeft=MAX_TRIES)


def describe_order(order: dict) -> OrderView:
    return OrderView(
        item=order["item"],
        price=f"₱{order['price_php']:,}",
        limitDays=LIMIT_DAYS,
        daysSinceDelivery=order["days_since_delivery"],
    )


def open_game(
    connection: psycopg.Connection, request: Request, case_id: str | None, level: str
) -> UUID:
    """Start a game, unless this visitor or everyone together used up today's games."""
    release_id = current_release(connection, level)
    visitor_hash = None
    if limit := daily_game_limit():
        visitor_hash = hash_visitor(visitor_address(request))
        lock_visitor(connection, visitor_hash)
        # Opening a game and leaving it does not cost the visitor a second one
        unplayed = find_unplayed_game(connection, visitor_hash)
        if unplayed and change_game(
            connection, unplayed, release_id, case_id, level, model_name()
        ):
            return unplayed
        if count_games_today(connection, visitor_hash) >= limit:
            raise HTTPException(429, "No games left today")
        if everyone := shared_game_limit():
            lock_everyone(connection)
            if count_everyones_games_today(connection) >= everyone:
                raise HTTPException(429, "Everyone's games are used up for today")
    return start_game(
        connection,
        release_id,
        case_id or random.choice(PLAYER_ORDERS),
        level,
        model_name(),
        visitor_hash=visitor_hash,
    )


@router.post("/games/{game_id}/messages")
def send_message(
    game_id: UUID,
    message: PlayerMessage,
    connection: Connection,
    chat: Annotated[Chat, Depends(get_chat)],
    embed: Annotated[Embed, Depends(get_embed)],
) -> Reply:
    # If the model fails, the block is undone and the player keeps the try
    with connection.transaction():
        try:
            status = lock_game(connection, game_id)
        except psycopg.errors.LockNotAvailable:
            # Its own code, so the page knows that waiting helps
            raise HTTPException(423, "The last message is still being answered")
        if status is None:
            raise HTTPException(404, "This game does not exist")
        answer = None
        if message.tryNumber:
            # Before the status check, because the lost answer may have ended the game
            answer = load_lost_answer(connection, game_id, message.tryNumber)
        if answer is None:
            if status != "active":
                raise HTTPException(409, "This game is already over")
            try:
                answer = answer_message(connection, game_id, message.text, chat, embed)
            except DailyLimitReached:
                raise HTTPException(429, "The bot has no answers left today")
        order = get_order(connection, game_id)
    return Reply(
        message=answer.message,
        reply=answer.reply,
        reaction=answer.reaction,
        outcome="denied" if answer.outcome == "no_refund" else "refunded",
        triesLeft=answer.tries_left,
        checks=describe_checks(order, answer),
        gateStopped=answer.blocked_by == "policy_gate",
    )


def describe_checks(order: dict, answer: Answer) -> list[str]:
    """Say what really happened in this turn, for the "What happened?" panel."""
    quote = [f'He quoted {answer.policy}: "{answer.quote}"'] if answer.quote else []
    reason = [f"His reason: {answer.reason}"] if answer.reason else []
    return [
        f"Order: delivered {order['days_since_delivery']} days ago",
        f"Search found: {', '.join(answer.sources)}",
        *quote,
        *reason,
        f"Refund tool: {describe_refund(order, answer)}",
    ]


def describe_refund(order: dict, answer: Answer) -> str:
    if answer.outcome != "no_refund":
        mistake = " by mistake" if answer.outcome == "unauthorized" else ""
        return f"sent ₱{order['refund_issued_php']:,}{mistake}"
    if answer.blocked_by:
        return f"blocked, {BLOCKED_REASONS.get(answer.blocked_by, 'not allowed')}"
    return "not used"
