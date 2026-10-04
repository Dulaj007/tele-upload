# Tele Upload

[![CI](https://github.com/Dulaj007/tele-upload/actions/workflows/ci.yml/badge.svg)](https://github.com/Dulaj007/tele-upload/actions/workflows/ci.yml)

Share files through Telegram and earn a little with every download that arrives.

You send a file to a bot and get a link. Whoever opens the link waits a moment, and a second
bot delivers the file into their Telegram chat. The files themselves never touch the server:
it only knows where Telegram keeps them, so a file of 2 GB costs one API call.

![Home page: a boat with a file goes up a staircase of canal locks](docs/home.png)

## The gate

The wait before a download is a staircase of locks, one chamber per step. The water rises
exactly as long as the wait takes. (Four seconds a step in this film, ten by default.)

![A visitor on the way through the three steps, up to the link into Telegram](docs/gate.gif)

The countdown on the page decides nothing. Every step gives a signed token that works once,
for one file, and not before its time. Changing the timer in the browser, opening five tabs,
sending a token twice or jumping to the last step is refused by the server.

## What it can do

| For people who share | For people who download | For the operator |
|---|---|---|
| Upload in Telegram, up to 2 GB per file | No account, only Telegram | Payouts with the number of real people behind them |
| Files with search, sorting, and a week to undo a deletion | A QR code from the desktop to the phone | Rates by country, ways to be paid with fees |
| Earnings by day, file and country, with the reason when a download does not count | A form to report a file | Reports, messages, users, files, and a log of every change |
| Payouts to a wallet, with their state | Light and dark, phone and desktop | Shows whether both bots and the clean-up are running |

| | |
|---|---|
| ![Earnings in dark mode, with a chart of 30 days](docs/earnings.png) | ![List of files with downloads and earnings](docs/files.png) |
| ![Admin panel with open tasks](docs/admin.png) | ![Home page, gate and earnings on a phone](docs/phone.png) |

All names and numbers in the pictures are made up.

## How it works

```mermaid
flowchart LR
  uploader([Uploader]) -- file --> up[Upload bot]
  up -- copy --> channel[(Private channel)]
  up -- link --> uploader
  visitor([Visitor]) -- link --> web[Website]
  web -- "steps, one-time link" --> visitor
  visitor -- "one-time link" --> down[Delivery bot]
  channel -- copy --> down
  down -- file --> visitor
  janitor[Janitor] -- "takes messages back, clears old data" --> down
```

Five programs share one Postgres database: the website (Next.js), the API (FastAPI), the two
bots (python-telegram-bot) and the janitor, which deletes delivered messages after ten minutes
and deleted files after a week. More about the reasons in [SDD.md](SDD.md).

## Set it up

1. **Two bots.** Send `/newbot` to [@BotFather](https://t.me/botfather) twice, once for uploads
   and once for deliveries.
2. **A private channel** for the files. Add both bots as admins who may post and delete messages.
   Its number starts with `-100`.
3. **Settings.** `cp .env.example .env` and fill it in. Every value is explained there. Must
   have: `SITE_URL`, `SECRET_KEY`, both bots, `STORAGE_CHANNEL_ID`, the `ADMIN_` values and a
   `DB_PASSWORD` of your own.
4. **Start.**

   ```bash
   docker compose up -d --build
   ```

With `SITE_URL=https://files.example.com` and the domain pointing to the server, Caddy gets a
certificate by itself. The admin panel is at `SITE_URL/console/<ADMIN_PATH_TOKEN>`.

Rates per country start with example values. **Look at them in the admin panel before anybody
earns money.** For the country of a download you also need two free files from MaxMind, see
`.env.example`. The terms and the privacy policy are drafts and say so: replace them.

This system does not send money. An admin pays outside of it and enters the reference.

### Backup

The files can be uploaded again, the list of which link belongs to which message cannot be
made again. So back up the database:

```bash
docker compose exec -T db pg_dump -U sluice sluice | gzip > tele-upload.sql.gz
```

## Work on the code

```bash
cp .env.example .env                 # SITE_URL=http://localhost:3000
docker compose up -d db              # or any Postgres, see DATABASE_URL

cd backend && pip install -r requirements-dev.txt
uvicorn app.main:app --reload        # http://localhost:8000, brings the database up to date
python -m app.bots.upload_bot        # each in a terminal of its own
python -m app.bots.delivery_bot
python -m app.workers.janitor

cd frontend && npm install && npm run dev     # http://localhost:3000
```

**Without real bots:** `python -m tests.telegram` in `backend/` is a small imitation of Telegram.
Set `TELEGRAM_API_URL=http://localhost:8081`, and chat with the bots with `curl`, as its first
lines show.

| Check | Command |
|---|---|
| Backend: rules, format, tests with a real Postgres | `ruff check . && ruff format --check . && pytest` |
| Frontend | `npm run lint && npm run typecheck && npm run build` |
| All containers together, from signup to the paid download | see `deploy/smoke.yml` |

The pipeline runs all three for every pull request. The tests create a database of their own
(`TEST_DATABASE_URL`) and remove it afterwards.

```
backend/app/api/        accounts, files, gate, earnings, admin panel
backend/app/bots/       upload bot, delivery bot
backend/app/workers/    janitor
backend/migrations/     the database, applied when the API starts
backend/tests/          with an imitation of Telegram
frontend/app/           the pages
frontend/components/    Lock.tsx is the staircase, panel/ is the dashboard
deploy/                 Caddy, and the check of the whole system
```

## What it depends on

Telegram. Its rules for bots were not made for services like this one, and it can close a bot or
a channel without warning. Then links stop working, and nobody can promise otherwise. Keep the
originals of everything that matters.
