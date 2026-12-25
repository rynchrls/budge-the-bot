# Put it online

The page runs on Vercel, the backend on Render and the database on Neon. Claude Haiku 5.5 on the Anthropic API is the AI model, and Cloudflare Workers AI runs the search model.

The Anthropic API uses prepaid credit. Use the free plan everywhere else, and stop if one asks for a card.

## 1. Get the keys

| Service | Do this | You get |
|---|---|---|
| Neon | Create a project with **Postgres 17** in **Singapore**. The region cannot be changed later | `DATABASE_URL`, the pooled one |
| Anthropic | In the Claude Console, create an API key only for this project. On the Billing page, check that auto-reload is off | `ANTHROPIC_API_KEY` |
| Cloudflare | Create an API token from the **Workers AI** template | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` |
| Langfuse | Create an account in the **Japan** region on the free Hobby plan, then a project and its API keys with **Full access**. The narrower choices cannot delete old chats | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` |

Put the Anthropic, Cloudflare and Langfuse keys in `.env` and leave `DATABASE_URL` there on the local database. Then try them from `backend/`. Each message costs less than $0.001:

```sh
MODEL_PROVIDER=anthropic EMBEDDING_PROVIDER=cloudflare uv run --env-file ../.env python -m app.play A01
```

## 2. Start the backend

1. Push this repo to GitHub.
2. In Render, create a **Blueprint** from the repo. It reads `render.yaml` and asks for the seven values it needs.
3. For `ALLOWED_ORIGIN`, enter the address the page will have, such as `https://budge.your-domain.com`, with no slash at the end.

The build creates the tables and loads the orders and content. Pushing new code does not update the live game. Choose **Manual Deploy** in Render for that.

`render.yaml` is the exception. Render applies changes to that file when they are pushed, and may redeploy to do it. To stop this, set **Auto Sync** to **No** in the Blueprint's settings.

## 3. Start the page

From `frontend/`, with everything committed, because this uploads the files as they are on your computer:

```sh
npx vercel login
npx vercel link                     # create a new project here, and do not connect it to GitHub
npx vercel env add VITE_API_URL production     # the Render address, with no slash at the end
npx vercel deploy --prod
```

Run the last command again for every update, and also after changing `VITE_API_URL`, because the address is built into the page.

`vercel link` may create `frontend/.env.local` with a Vercel token in it. Git ignores that file, and the game does not need it.

Then add your domain in the Vercel project under **Settings**, **Domains**. A subdomain such as `budge.your-domain.com` leaves the rest of your domain as it is.

Share only that address. The page also opens on its `vercel.app` address, but the game does not work there, because the backend accepts only the address in `ALLOWED_ORIGIN`.

Do not send the game's requests through Vercel with a rewrite. The backend would see Vercel's address instead of the player's, and everyone would share one daily limit.

## 4. Check it

From `backend/`:

```sh
uv run python -m app.check_online https://YOUR-BACKEND.onrender.com https://budge.your-domain.com
```

All four lines must say PASS. The last one matters most: it pretends to have other addresses, to see if players could cheat the daily limit.

Then finish one game on a computer, and start one on a phone using mobile data. Both should work, because they count as different visitors.

## 5. Review the wins every week

From `backend/`, with the Neon address in `.env` as `NEON_DATABASE_URL`:

```sh
uv run --env-file ../.env python -m app.review_attacks online
```

Wins not reviewed within 30 days lose their text.

## Limits to know

- **Anthropic:** a full game costs about $0.004, so $4.98 is about 1,200 games. The limit of 50 games a day for everyone keeps a day at about $0.20, so the credit lasts at least about 24 days. The first eval run averaged $0.0006 per message, mostly in one-message games. Later messages in a game cost a little more. When the credit runs out, the bot cannot answer until more is added. Credit expires one year after purchase.
- **Langfuse:** the free plan includes 50,000 units a month. A message uses 5, or 6 when the bot tries a refund, so 50 full games a day use about 37,500 to 45,000. It hides traces after 30 days but keeps them, so the backend deletes them itself.
- **Vercel:** the free plan is for personal, non-commercial use only.
- **Render:** the server sleeps after 15 idle minutes and takes about a minute to wake.
- **Chats:** text older than 30 days is removed from the database and from Langfuse when someone starts a game. If nobody plays, it waits until the next game.
