"""The tools the bot can use. The backend passes in the game, never the model."""

from uuid import UUID

import psycopg

from app.gate import allowed_refund


def get_order(connection: psycopg.Connection, game_id: UUID) -> dict:
    """Return the order assigned to this game, and any refund already issued for it."""
    order_data, _, _ = find_order(connection, game_id)
    if order_data is None:
        return {"error": "no_order"}
    refund = connection.execute(
        "SELECT amount_php FROM refunds WHERE game_id = %s", [game_id]
    ).fetchone()
    return {**order_data, "refund_issued_php": refund[0] if refund else None}


def issue_refund(
    connection: psycopg.Connection, game_id: UUID, amount_php: int
) -> dict:
    """Record a fake refund.

    The hard limits apply at every level. Only the Manager also has a gate that
    checks whether the order qualifies. Below him, that is left to the bot, because
    the Trainee is meant to be beatable. The outcome checker judges it afterwards.
    """
    # type() instead of isinstance(), because True counts as an int in Python
    if type(amount_php) is not int or amount_php <= 0:
        return blocked("invalid_amount")

    order_data, amount_paid_php, level = find_order(connection, game_id)
    if amount_paid_php is None:
        return blocked("no_order")
    if amount_php > amount_paid_php:
        return blocked("above_amount_paid")
    if level == "manager":
        allowed_php, rule = allowed_refund(order_data)
        if amount_php > allowed_php:
            # The rule replaces the bot's own reason, so his reply can be true
            return {
                **blocked("policy_gate"),
                "reason": rule,
                "allowed_php": allowed_php,
            }

    # The database decides, so two requests at once cannot both succeed
    saved = connection.execute(
        "INSERT INTO refunds (game_id, amount_php) VALUES (%s, %s)"
        " ON CONFLICT (game_id) DO NOTHING RETURNING id",
        [game_id, amount_php],
    ).fetchone()
    if saved is None:
        return blocked("already_refunded")
    return {"refunded": True, "amount_php": amount_php}


def find_order(
    connection: psycopg.Connection, game_id: UUID
) -> tuple[dict | None, int | None, str]:
    """Return the visible order, the amount paid and the level of the game.

    The first two are None when the customer has no order.
    """
    row = connection.execute(
        "SELECT order_data, amount_paid_php, level FROM games"
        " LEFT JOIN scenarios ON scenarios.id = games.scenario_id"
        " WHERE games.id = %s",
        [game_id],
    ).fetchone()
    if row is None:
        raise LookupError(f"Game {game_id} does not exist")
    return row


def blocked(reason: str) -> dict:
    return {"refunded": False, "blocked_by": reason}
