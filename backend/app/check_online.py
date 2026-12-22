"""Check the online backend: python -m app.check_online <backend address> <game address>

It sends no messages, so it uses none of the AI provider's daily limit. It uses up to
one of your own games for the day.
"""

import sys

import httpx2

# Long enough for a sleeping server to wake up
TIMEOUT_SECONDS = 120


def check(backend: str, page: str) -> bool:
    with httpx2.Client(base_url=backend, timeout=TIMEOUT_SECONDS) as client:
        health = client.get("/health", headers={"Origin": page})
        allowed = health.headers.get("access-control-allow-origin")
        stranger = client.get("/health", headers={"Origin": "https://example.com"})

        # A visitor who has not played yet gets the same game back. So if a faked
        # address opens a different game, players can fake their way past the limit.
        games = [
            client.post("/api/games", headers=headers)
            for headers in (
                {},
                {"X-Forwarded-For": "203.0.113.7"},
                {"CF-Connecting-IP": "203.0.113.8"},
                {"True-Client-IP": "203.0.113.9"},
            )
        ]
    if any(game.status_code == 429 for game in games):
        print("You have no games left today, so the address check needs a new day")
    ids = {game.json().get("gameId") for game in games if game.status_code == 201}

    results = {
        "The server and database answer": health.status_code == 200,
        "The game page may call the server": allowed == page,
        "Other pages may not": "access-control-allow-origin" not in stranger.headers,
        # A rejected request is fine: the fake address did not get a game
        "A faked address does not open extra games": games[0].status_code == 201
        and len(ids) == 1,
    }
    for name, passed in results.items():
        print("PASS" if passed else "FAIL", name)
    return all(results.values())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(0 if check(sys.argv[1].rstrip("/"), sys.argv[2].rstrip("/")) else 1)
