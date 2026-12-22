# Budge the Bot

A browser game where players get five messages to trick an AI support bot into an unauthorized refund. Every confirmed trick becomes a permanent test.

Work in progress. So far there is a database with 28 fake orders, a hello page, the fake store's content and the test cases.

## Run it

You need Docker and [uv](https://docs.astral.sh/uv/).

```sh
cp .env.example .env
docker compose up -d --wait
cd backend
uv run --env-file ../.env python -m app.setup_db
uv run --env-file ../.env uvicorn app.main:app --reload
```

Open <http://localhost:8000/health>. It reports `ok` when the database is running with pgvector installed.

## Test it

From `backend/`, with the database running:

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
```
