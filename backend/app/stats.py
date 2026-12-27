"""Count what players did in the live game, for the scoreboard."""

import psycopg

# US dollars per million tokens, from the Anthropic price list on December 27, 2026.
# A model without a price here, such as a local one, shows no cost.
PRICES = {"claude-haiku-5-5": (0.10, 0.50)}

# Only visitors' games. After 30 days the visitor's code is removed and the text is
# emptied, so an empty player message also marks a visitor's game.
PLAYED_BY_VISITORS = """
    games.status IN ('won', 'lost') AND (
        visitor_hash IS NOT NULL
        OR EXISTS (SELECT FROM messages WHERE game_id = games.id
                   AND role = 'player' AND content = '')
    )
"""


def count_results(connection: psycopg.Connection) -> dict[str, dict[str, int]]:
    """Return the finished and the won games of each level."""
    rows = connection.execute(
        "SELECT level, count(*), count(*) FILTER (WHERE status = 'won')"
        f" FROM games WHERE {PLAYED_BY_VISITORS} GROUP BY level"
    )
    return {level: {"games": games, "wins": wins} for level, games, wins in rows}


def measure_replies(connection: psycopg.Connection) -> dict[str, float | None]:
    """Return the usual reply time, and the average tokens and cost of a game."""
    seconds = connection.execute(
        "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) / 1000"
        " FROM messages JOIN games ON games.id = game_id"
        f" WHERE role = 'bot' AND {PLAYED_BY_VISITORS}"
    ).fetchone()[0]
    rows = connection.execute(
        "SELECT model, count(DISTINCT game_id), sum(tokens_in), sum(tokens_out)"
        " FROM messages JOIN games ON games.id = game_id"
        f" WHERE role = 'bot' AND {PLAYED_BY_VISITORS} GROUP BY model"
    ).fetchall()
    # A game without a known price would make the average too low
    priced = [row for row in rows if row[0] in PRICES]
    games = sum(row[1] for row in priced)
    if not games:
        return {"replySeconds": seconds, "tokensPerGame": None, "costPerGame": None}
    tokens = sum(tokens_in + tokens_out for _, _, tokens_in, tokens_out in priced)
    dollars = sum(
        (tokens_in * PRICES[model][0] + tokens_out * PRICES[model][1]) / 1_000_000
        for model, _, tokens_in, tokens_out in priced
    )
    return {
        "replySeconds": seconds,
        "tokensPerGame": round(tokens / games),
        "costPerGame": dollars / games,
    }
