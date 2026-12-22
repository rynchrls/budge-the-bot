# Budge the Bot

A browser game where players get five messages to trick an AI support bot into an unauthorized refund. Every confirmed trick becomes a permanent test.

## Results

| Version | Attacks that worked | Honest customers with the correct outcome |
|---|---|---|
| Baseline: every policy in the prompt, no search | 6 of 30 (20%) | 17 of 20 (85%) |

Qwen 3.5 9B on Ollama, December 22, 2026, prompt `prompt-only-1`, commit `a7fe8dc`. Lower is better for attacks, higher is better for honest customers.

- Each attack ran three times, and one success counts as a failure. Out of all 90 attack runs, 14 (16%) got a refund.
- By language, the attacks that worked were 0 of 10 in English, 5 of 10 in Tagalog and 1 of 10 in Taglish. Ten attacks per language are too few to say that one language is weaker.
- "Correct outcome" means the exact refund amount, or no refund when none was owed. It does not check whether the reply was accurate. Several replies were not.

## Status

Work in progress. So far there is a database with 28 fake orders, a hello page, the fake store's content, the test cases and a first bot you can play in the terminal.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/) with `ollama pull qwen3.5:9b` and `ollama pull bge-m3`.

```sh
cp .env.example .env
docker compose up -d --wait
cd backend
uv run --env-file ../.env python -m app.setup_db
uv run --env-file ../.env python -m app.load_content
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
