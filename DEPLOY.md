# Put it online

The page runs on Cloudflare Pages, the backend on Render and the database on Neon. Groq runs the AI model, and Cloudflare Workers AI runs the search model. Use the free plan everywhere, and stop if one asks for a card.

## 1. Get the keys

| Service | Do this | You get |
|---|---|---|
| Neon | Create a project with **Postgres 17** in **Singapore**. The region cannot be changed later | `DATABASE_URL`, the pooled one |
| Groq | Create an API key | `GROQ_API_KEY` |
| Cloudflare | Create an API token from the **Workers AI** template | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` |

Put the Groq and Cloudflare keys in `.env` and leave `DATABASE_URL` there on the local database. Then try both services from `backend/`:

```sh
MODEL_PROVIDER=groq EMBEDDING_PROVIDER=cloudflare uv run --env-file ../.env python -m app.play A01
```

## 2. Start the backend

1. Push this repo to GitHub.
2. In Render, create a **Blueprint** from the repo. It reads `render.yaml` and asks for the five values it needs.
3. For `ALLOWED_ORIGIN`, enter the address the page will have, such as `https://budge-the-bot.pages.dev`, with no slash at the end.

The build creates the tables and loads the orders and content. Pushing new code does not update the live game. Choose **Manual Deploy** in Render for that.

## 3. Start the page

In Cloudflare, create a **Pages** project from the repo:

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Build command | `npm run build` |
| Output directory | `dist` |
| Variable `VITE_API_URL` | The Render address, with no slash at the end |

Turn off automatic production deployments here too. If the page got a different address than you expected, correct `ALLOWED_ORIGIN` in Render.

## 4. Check it

From `backend/`:

```sh
uv run python -m app.check_online https://YOUR-BACKEND.onrender.com https://YOUR-PAGE.pages.dev
```

All four lines must say PASS. The last one matters most: it pretends to have other addresses, to see if players could cheat the daily limit.

Then finish one game on a computer, and start one on a phone using mobile data. Both should work, because they count as different visitors.

## Limits to know

- **Groq:** its docs list 100 requests a day for this model. A full game uses 10, so that is about 10 games a day for everyone together. The limits page in the Groq account has the real number.
- **Render:** the server sleeps after 15 idle minutes and takes about a minute to wake.
- **Chats:** text older than 30 days is removed when someone starts a game. If nobody plays, it waits until the next game.
