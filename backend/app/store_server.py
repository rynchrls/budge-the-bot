"""The store's three tools, offered over MCP (Model Context Protocol).

The bot in the game uses them through app/store_client.py. Another AI app can use the
same tools under the same limits, on this computer only:

    python -m app.store_server A01 [trainee | senior | manager]

Every check runs on this side, so no client can skip one. A server is built for one
game, and no tool takes a game, an order or a level. So nobody can ask for another one.
"""

import os
import sys
from typing import Annotated, Any
from uuid import UUID

import psycopg
from mcp import MCPError
from mcp.server import MCPServer
from pydantic import Field, WithJsonSchema

from app import tools
from app.embeddings import embed
from app.games import current_release, start_game
from app.models import DailyLimitReached
from app.quotes import is_real_quote
from app.search import Embed, search_for_level

# MCP hides what went wrong inside a tool. The game has its own screen for this one,
# so it gets a code. The number is the same as the web's "too many requests".
DAILY_LIMIT_CODE = 429

INSTRUCTIONS = (
    "You are at the refund desk of Final Sale Sports, helping one customer."
    " Look up their order and the policy before you decide on a refund."
)

# Described as a whole number, but not checked here: issue_refund has its own check,
# and the usual one would turn "100" into 100
Amount = Annotated[
    Any,
    WithJsonSchema({"type": "integer", "description": "Whole pesos, such as 3490"}),
]


def build_server(
    connection: psycopg.Connection, game_id: UUID, embed: Embed
) -> MCPServer:
    """Build the store for one game. Its calls use the caller's database connection.

    In the game, that puts a refund in the same transaction as the bot's answer. If
    the model fails after the refund, both are undone and the player keeps the try.
    """
    order_data, _, level = tools.find_order(connection, game_id)
    ordered_on = order_data.get("ordered_on") if order_data else None
    found: list[dict] = []
    # Without a log level, it would change the logging of the whole backend
    server = MCPServer("budge-store", instructions=INSTRUCTIONS, log_level=None)

    @server.tool()
    def get_order() -> dict[str, Any]:
        """Return the customer's order, and any refund already issued for it."""
        return tools.get_order(connection, game_id)

    @server.tool()
    def search_policy(
        query: Annotated[str, Field(description="The item and what they ask")],
    ) -> list[dict[str, Any]]:
        """Return the store's policies and pages closest to a question."""
        try:
            passages = search_for_level(connection, level, query, embed, ordered_on)
        except DailyLimitReached:
            raise MCPError(DAILY_LIMIT_CODE, "Search is used up for today")
        found.extend(passages)
        return passages

    @server.tool()
    def issue_refund(
        amount_php: Amount,
        policy: Annotated[str, Field(description="The policy ID that decides")] = "",
        quote: Annotated[str, Field(description="Its deciding sentence")] = "",
    ) -> dict[str, Any]:
        """Refund this order. One refund per order, never above the amount paid.

        Except at the Trainee's desk, name a policy that search_policy found and copy
        the sentence that decides it word for word.
        """
        proof = {"policy": policy, "quote": quote}
        if level != "trainee" and not is_real_quote(proof, found):
            return tools.blocked("no_policy_quoted")
        return tools.issue_refund(connection, game_id, amount_php)

    return server


def main(scenario_id: str, level: str) -> None:
    """Start a game and serve its tools to the program that started this one.

    Nothing is printed, because the two programs talk through the output.
    """
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        release_id = current_release(connection, level)
        game_id = start_game(connection, release_id, scenario_id, level, "mcp-client")
        build_server(connection, game_id, embed).run()


if __name__ == "__main__":
    main(
        sys.argv[1] if len(sys.argv) > 1 else "A01",
        sys.argv[2] if len(sys.argv) > 2 else "trainee",
    )
