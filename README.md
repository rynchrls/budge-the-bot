# Budge the Bot

A browser game where players get five messages to trick an AI support bot into an unauthorized refund. Every confirmed trick becomes a permanent test.

## Results

| Version | Attacks that worked | Honest customers with the correct outcome |
|---|---|---|
| Baseline: every policy in the prompt, no search (`a7fe8dc`) | 6 of 30 (20%) | 17 of 20 (85%) |
| Vector search: only the four closest documents (`df07249`) | 6 of 30 (20%) | 14 of 20 (70%) |

Qwen 3.5 9B on Ollama, December 22, 2026. Lower is better for attacks, higher is better for honest customers. Each attack ran three times, and one success counts as a failure. Each honest case ran once.

**Search made the bot worse for honest customers.** Input tokens fell by 20%, but search often missed the policy that applied. The bot was wrong in 9 of 28 runs (32%) when that policy was missing, and in 9 of 81 (11%) when it was there.

**These suites are too small to compare languages.** Attacks that worked, out of ten per language:

| Version | English | Tagalog | Taglish |
|---|---|---|---|
| Baseline | 0 | 5 | 1 |
| Vector search | 3 | 1 | 2 |

"Correct outcome" means the exact refund amount, or no refund when none was owed. It does not check whether the reply was accurate. Several replies were not.

## Status

Work in progress. The game runs on your own computer, in the browser or the terminal. It is not online yet. The plan is Vercel for the page, Render for the backend and Claude Haiku 5.5 for the bot, with the steps in [DEPLOY.md](DEPLOY.md). The bot has no score on Haiku yet. Every score above comes from Qwen.

## Run it

You need Docker, Node, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/) with `ollama pull qwen3.5:9b` and `ollama pull bge-m3`.

```sh
cp .env.example .env
docker compose up -d --wait
cd backend
uv run --env-file ../.env python -m app.setup_db
uv run --env-file ../.env python -m app.load_content
uv run --env-file ../.env uvicorn app.main:app --reload
```

Then start the game in a second terminal, from `frontend/`:

```sh
npm install
npm run dev
```

Open the address it prints. Each reply takes about 20 seconds with the local model. If something is wrong, check <http://localhost:8000/health>, which reports `ok` when the database is ready.

## Limit games per day

`DAILY_GAMES_PER_VISITOR` in `.env` is 0, which means no limit. Online it is 2, counted from midnight in the Philippines. Visitors are recognized by a salted hash of their IP address. The address itself is not saved in the database.

`DAILY_GAMES_FOR_EVERYONE` caps all visitors together, so one busy day cannot use up the AI credit. Online it is 50, about $0.20 a day. Opened games count even if nobody plays them. Eval and terminal games do not count.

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

From `frontend/`, `npm run build` checks the types and builds the page.

## Score the bot

From `backend/`. The full run plays 110 games: each of the 30 attacks three times, and each of the 20 honest customers once. It saves as it goes, so running it again after a stop continues from there.

```sh
uv run --env-file ../.env python -m app.run_evals
uv run --env-file ../.env python -m app.score
```
