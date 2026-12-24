# jimi

A modular AI workspace for building, learning, and running agents.

Version 0.1.0 is in progress. So far there is an app shell with tabs, themes and switchable modules, and a command that creates a module.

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

4. Prepare the database. Run this again after every update and after adding a module:

   ```powershell
   uv run jimi migrate
   ```

5. Start the API and the web page. Ctrl+C stops both; answer `Y` if Windows asks to terminate the batch job.

   ```powershell
   corepack pnpm dev
   ```

Open <http://127.0.0.1:5173>. The API is on <http://127.0.0.1:8000>, with its health at `/api/health`. Both restart or refresh when you change code, and both accept connections from this computer only. To use other ports, set `JIMI_API_PORT` and `JIMI_WEB_PORT` before you start.

Run every command from the repository root.

## Create a module

Stop Jimi, then:

```powershell
uv run python scripts/new_module.py notes "My notes"
corepack pnpm install
uv run jimi migrate
corepack pnpm dev
```

The first value is the module's id: 2 to 40 lowercase letters, digits or `_`, starting with a letter. The second is the name people see. The module now has a page in the sidebar, an API under `/api/modules/notes`, its own `notes` database schema, and tests, all in `modules/notes`. Switch it on or off on the Modules page.

To remove a module, stop Jimi, delete its folder, and run `corepack pnpm install` and `uv sync`. Its data stays in its database schema until you drop that yourself.

## Components

While Jimi runs, <http://127.0.0.1:5173/showcase.html> shows every component of `@jimi/ui` in both themes and both directions. It is not part of the build.

## Checks

CI runs the same checks on every push and pull request, and also on a freshly created module.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run python scripts/check_boundaries.py
uv run pytest
corepack pnpm lint
corepack pnpm typecheck
corepack pnpm test
corepack pnpm build
```

The Python tests use `TEST_DATABASE_URL` and **erase the `core` schema and every module's schema in it**. They refuse any database whose name does not end in `_test`.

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
| `packages/ui` | `@jimi/ui`: colors, fonts and components, in the style of shadcn/ui. |
| `packages/web-sdk` | `@jimi/web-sdk`: the contract for a module's web page. |
| `apps/web` | The shell: sidebar, tabs, Home, Modules and Settings. Its text is in `src/i18n/en.json`. |
| `modules` | One folder per module. |
| `templates/module` | What a new module starts from. |
| `docs/adr` | Why things are the way they are. |
