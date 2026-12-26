"""The bot's side of the store's tools. It calls them over MCP, like any other client.

The server runs inside the backend and the two talk in memory, so the tools have no
public address. MCP is async and the rest of the backend is not, so each call opens a
short connection of its own, which takes about 2 milliseconds.
"""

from typing import Any
from uuid import UUID

import anyio
import psycopg
from mcp import Client, MCPError

from app.models import DailyLimitReached
from app.search import Embed
from app.store_server import DAILY_LIMIT_CODE, build_server


class ToolFailed(Exception):
    """A tool broke. The server's log says why."""


class Store:
    """The tools for one game."""

    def __init__(self, connection: psycopg.Connection, game_id: UUID, embed: Embed):
        self.server = build_server(connection, game_id, embed)

    def get_order(self) -> dict:
        return self.call("get_order")

    def search_policy(self, query: str) -> list[dict]:
        # MCP results are objects, so a list comes inside one
        return self.call("search_policy", query=query)["result"]

    def issue_refund(self, amount_php: int, policy: str = "", quote: str = "") -> dict:
        return self.call(
            "issue_refund", amount_php=amount_php, policy=policy, quote=quote
        )

    def call(self, tool: str, **arguments: Any) -> dict:
        async def ask() -> Any:
            async with Client(self.server) as client:
                try:
                    return await client.call_tool(tool, arguments)
                except MCPError as error:
                    # Returned, because leaving the connection would wrap it in a group
                    return error

        result = anyio.run(ask)
        if isinstance(result, MCPError):
            if result.code == DAILY_LIMIT_CODE:
                raise DailyLimitReached from result
            raise ToolFailed(tool) from result
        if result.is_error:
            raise ToolFailed(f"{tool}: {result.content[0].text}")
        return result.structured_content
