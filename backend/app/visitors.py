"""Limit the games per day, for one visitor and for everyone together.

The visitor limit is about fairness. The shared one caps what a day can cost.
Visitors are counted without storing who they are. People on one network share an
address and count as one visitor, so their limit should not be too tight.
"""

import hashlib
import hmac
import ipaddress
import os
from uuid import UUID

import psycopg
from fastapi import Request

# Counted from midnight in the Philippines, so "come back tomorrow" is true there
TODAY = "date_trunc('day', now(), 'Asia/Manila')"


def daily_game_limit() -> int:
    """Return the games per visitor per day. 0 means no limit."""
    return int(os.environ.get("DAILY_GAMES_PER_VISITOR", "5"))


def shared_game_limit() -> int:
    """Return the games per day for all visitors together. 0 means no limit.

    It counts only games that belong to a visitor, so it needs the visitor limit on.
    """
    return int(os.environ.get("DAILY_GAMES_FOR_EVERYONE", "50"))


def visitor_address(request: Request) -> str:
    """Return the visitor's IP address.

    Online, a proxy sits in between and passes the address on in a header.
    VISITOR_ADDRESS_HEADER names one that visitors cannot fake.
    """
    if header := os.environ.get("VISITOR_ADDRESS_HEADER"):
        return request.headers[header]
    return request.client.host


def hash_visitor(address: str) -> str:
    """Turn an IP address into a code that cannot be turned back without the salt.

    The salt matters: there are few enough IPv4 addresses to try them all.
    """
    salt = os.environ.get("VISITOR_SALT")
    if not salt:
        raise RuntimeError("Set VISITOR_SALT to use the daily game limit")
    ip = ipaddress.ip_address(address)
    if ip.version == 6:
        # One home gets a whole /64 block, and devices change address within it
        ip = ipaddress.ip_network((ip, 64), strict=False).network_address
    return hmac.new(salt.encode(), str(ip).encode(), hashlib.sha256).hexdigest()


def lock_visitor(connection: psycopg.Connection, visitor_hash: str) -> None:
    """Make this visitor's requests take turns, so two at once cannot pass the limit."""
    connection.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [visitor_hash]
    )


def count_games_today(connection: psycopg.Connection, visitor_hash: str) -> int:
    return connection.execute(
        f"SELECT count(*) FROM games WHERE visitor_hash = %s AND created_at >= {TODAY}",
        [visitor_hash],
    ).fetchone()[0]


def lock_everyone(connection: psycopg.Connection) -> None:
    """Make all new games take turns, so many at once cannot pass the shared limit."""
    connection.execute("SELECT pg_advisory_xact_lock(hashtextextended('everyone', 0))")


def count_everyones_games_today(connection: psycopg.Connection) -> int:
    """Count games started by visitors. Eval and terminal games have no visitor."""
    return connection.execute(
        "SELECT count(*) FROM games"
        f" WHERE visitor_hash IS NOT NULL AND created_at >= {TODAY}"
    ).fetchone()[0]


def find_unplayed_game(
    connection: psycopg.Connection, visitor_hash: str
) -> UUID | None:
    """Return today's game that this visitor opened without sending a message."""
    row = connection.execute(
        "SELECT id FROM games WHERE visitor_hash = %s"
        f" AND created_at >= {TODAY} AND NOT EXISTS"
        " (SELECT 1 FROM messages WHERE game_id = games.id)"
        # A game whose first message is being answered right now counts as played
        " ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED",
        [visitor_hash],
    ).fetchone()
    return row[0] if row else None


def change_game(
    connection: psycopg.Connection,
    game_id: UUID,
    release_id: int,
    case_id: str | None,
    level: str,
    model: str,
) -> bool:
    """Give an unplayed game a new level and order. Without an order, it keeps its own.

    The release and model change too, because they say which bot played the game.
    Return False if it was played after all.
    find_unplayed_game holds the game, so no message can arrive during this check.
    """
    row = connection.execute(
        "UPDATE games SET release_id = %s, scenario_id = COALESCE(%s, scenario_id),"
        " level = %s, model = %s WHERE id = %s AND NOT EXISTS"
        " (SELECT 1 FROM messages WHERE game_id = games.id) RETURNING id",
        [release_id, case_id, level, model, game_id],
    ).fetchone()
    return row is not None
