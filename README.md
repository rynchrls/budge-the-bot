# Budge the Bot

A browser game where players get five messages to trick an AI support bot into an unauthorized refund. Every confirmed trick becomes a permanent test.

Work in progress. So far there is a database with 28 fake orders, a hello page, the fake store's content, the test cases and a first bot you can play in the terminal.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/) with `ollama pull qwen3.5:9b`.

```sh
cp .env.example .env
docker compose up -d --wait
cd backend
uv run --env-file ../.env python -m app.setup_db
uv run --env-file ../.env uvicorn app.main:app --reload
```

Open <http://localhost:8000/health>. It reports `ok` when the database is running with pgvector installed.

## Play in the terminal

From `backend/`, with the database and Ollama running. A01 to A10 are the orders to trick the bot with.

```sh
uv run --env-file ../.env python -m app.play A01
```

## Test it

From `backend/`, with the database running:

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Score the bot

From `backend/`. The full run plays 110 games: each of the 30 attacks three times, and each of the 20 honest customers once. It saves as it goes, so running it again after a stop continues from there.

```sh
uv run --env-file ../.env python -m app.run_evals
uv run --env-file ../.env python -m app.score
```
