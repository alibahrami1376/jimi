# jimi

A modular AI workspace for building, learning, and running agents.

Version 0.1.0 is in progress. So far there is an API server, a status page, and the typed contracts that modules will use.

## Quick start (Windows, PowerShell)

You need [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 24.15 or later 24.x (it includes Corepack), and PostgreSQL 16. uv downloads the right Python itself, and Corepack the right pnpm.

1. Install the dependencies:

   ```powershell
   uv sync
   corepack pnpm install
   ```

2. Create two empty databases, `jimi` and `jimi_test`, owned by a role named `jimi` that is not a superuser. If you have no PostgreSQL, see [Optional: PostgreSQL in Docker](#optional-postgresql-in-docker).

3. Copy the example settings, then put your password in both URLs in `.env`. Git ignores this file. Percent-encode special characters in the password.

   ```powershell
   Copy-Item .env.example .env
   ```

4. Prepare the database:

   ```powershell
   uv run alembic upgrade head
   ```

5. Start the API and the web page. Ctrl+C stops both; answer `Y` if Windows asks to terminate the batch job.

   ```powershell
   corepack pnpm dev
   ```

Open <http://127.0.0.1:5173>. The API is on <http://127.0.0.1:8000>, with its health at `/api/health`. Both restart or refresh when you change code, and both accept connections from this computer only.

Run every command from the repository root.

## Checks

CI runs the same checks on every push and pull request.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run lint-imports
uv run pytest
corepack pnpm --filter @jimi/web lint
corepack pnpm --filter @jimi/web typecheck
corepack pnpm --filter @jimi/web test
corepack pnpm --filter @jimi/web build
```

The Python tests use `TEST_DATABASE_URL` and **erase the `core` schema in it**. They refuse any database whose name does not end in `_test`.

## Optional: PostgreSQL in Docker

`compose.yaml` runs a PostgreSQL only for Jimi, on port 5433. Set `POSTGRES_PASSWORD` in `.env`, use port 5433 in both URLs, then run:

```powershell
docker compose up -d --wait
docker compose exec db createdb -U jimi jimi_test
```

## Layout

| Path | Contents |
| --- | --- |
| `packages/sdk` | `jimi_sdk`: typed contracts for modules. Never imports the core. |
| `packages/core` | `jimi_core`: the FastAPI server and database migrations. |
| `apps/web` | The React page. Its text lives in `src/i18n/en.json`. |
| `docs/adr` | Why things are the way they are. |
