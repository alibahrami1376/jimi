# jimi

A modular AI workspace for building, learning, and running agents.

Version 0.1.0 has an app shell with tabs, themes and switchable modules, a chat with the model you connect, a record of every model call, and a command that creates a module. [CHANGELOG.md](CHANGELOG.md) has the details.

## Install on Windows

Everything runs on your own computer. Type the commands in PowerShell.

You need [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 24.15 or later 24.x (it includes Corepack), and PostgreSQL 16. uv downloads the right Python itself, and Corepack the right pnpm.

1. Get the code. Run every later command in this folder.

   ```powershell
   git clone https://github.com/alibahrami1376/jimi
   cd jimi
   ```

2. Install the dependencies:

   ```powershell
   uv sync
   corepack pnpm install
   ```

3. Create a role and two empty databases. Run this as a PostgreSQL administrator, in pgAdmin or `psql`, one line at a time, with a password of your own:

   ```sql
   CREATE ROLE jimi LOGIN PASSWORD 'your-password';
   CREATE DATABASE jimi OWNER jimi;
   CREATE DATABASE jimi_test OWNER jimi;
   ```

   `jimi_test` is only for the tests. If you have no PostgreSQL, see [Optional: PostgreSQL in Docker](#optional-postgresql-in-docker).

4. Copy the example settings, then put your password in both URLs in `.env`. Git ignores this file. Percent-encode special characters in the password.

   ```powershell
   Copy-Item .env.example .env
   ```

5. Prepare the database:

   ```powershell
   uv run jimi migrate
   ```

6. Start the API and the web page. Ctrl+C stops both; answer `Y` if Windows asks to terminate the batch job.

   ```powershell
   corepack pnpm dev
   ```

Open <http://127.0.0.1:5173>. The API is on <http://127.0.0.1:8000>, with its health at `/api/health`. The API restarts and the page refreshes when you change code; after changes to `.env`, stop and start Jimi yourself. Both accept connections from this computer only. To use other ports, set `JIMI_API_PORT` and `JIMI_WEB_PORT` before you start.

To try it at once without a key, use the [test model](#connect-a-model).

### Update

Stop Jimi, then:

```powershell
git pull
uv sync
corepack pnpm install
uv run jimi migrate
```

### If something goes wrong

| What you see | What to do |
| --- | --- |
| The modules could not be loaded, right after the start | The API needs a few seconds longer than the page. Press **Try again**. |
| The API cannot reach the database | Check that PostgreSQL is running, and the password and port in `DATABASE_URL`. |
| The database is not reachable or not migrated | Run `uv run jimi migrate`. |
| Port 5173 or 8000 is already in use | Another Jimi may still be running. Close it, or use other ports. |
| A key is not set, although it is in `.env` | Stop Jimi and start it again. |

## Connect a model

Jimi uses one model at a time: OpenAI, Anthropic, Google Gemini, or any address that speaks OpenAI's language, such as [Ollama](https://ollama.com) on your own computer.

1. Put the key in `.env`, then restart Jimi. Keys are read only from there or from the environment. They are never stored in the database, logged, or sent to the web page.

   | Connection type | Line in `.env` |
   | --- | --- |
   | OpenAI | `OPENAI_API_KEY` |
   | Anthropic | `ANTHROPIC_API_KEY` |
   | Google Gemini | `GOOGLE_API_KEY` |
   | OpenAI-compatible | `OPENAI_COMPATIBLE_API_KEY`, only if the server asks for one |

2. On the Settings page, choose the type, write the model's name, and press Save. **Test connection** sends one short request, which a paid account is charged for.
3. Open Chat.

You can also set the model in `.env`: `JIMI_MODEL_PROVIDER` (`openai`, `openai_compatible`, `anthropic` or `google`), `JIMI_MODEL_NAME`, and `JIMI_MODEL_BASE_URL` for an OpenAI-compatible address, which also selects that type. Each one that is set wins over Settings, where it is then read-only. Empty the line and restart to get the saved choice back.

To try Jimi without a key, set `JIMI_TEST_MODEL=true` in `.env`, restart, and choose the test model. Its name picks what happens: `normal`, `slow` or `error`.

**What is sent.** Each chat message sends that whole conversation to the provider: your messages and the model's earlier replies, nothing else. Longer conversations therefore cost more. Closing the page or pressing Stop ends the request. LangSmith tracing is off, whatever other `LANGSMITH_*` variables say, unless you set `JIMI_LANGSMITH_TRACING=true`; it then also receives every conversation.

**What is kept.** Conversations are in the `chat` schema of your database. For every model call, `core.runs` records the model, times, tokens and result, but no text.

## Create a module

Stop Jimi, then:

```powershell
uv run python scripts/new_module.py notes "My notes"
corepack pnpm install
uv run jimi migrate
corepack pnpm dev
```

The first value is the module's id: 2 to 40 lowercase letters, digits or `_`, starting with a letter. The second is the name people see. The module now has a page in the sidebar, an API under `/api/modules/notes`, its own `notes` database schema, and tests, all in `modules/notes`. Switch it on or off on the Modules page.

A module that talks to the model, reads its runs or keeps settings asks for `models:use`, `runs:read` or `settings:use` in its manifest. `modules/chat` is an example.

A module can also show a card on the Home page, through `homeCard` in its `web/src/index.tsx`. Home itself lists the latest runs of all modules.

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
corepack pnpm test:e2e
```

The last one starts all of Jimi on ports 8011 and 5184 and uses it in the Microsoft Edge that comes with Windows, with the test model.

The tests use `TEST_DATABASE_URL` and refuse any database whose name does not end in `_test`. The Python tests **erase the `core` schema and every module's schema in it**, so do not run them at the same time as the end-to-end test.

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
| `e2e` | A test of the whole app in a real browser. |
| `templates/module` | What a new module starts from. |
| `docs/adr` | Why things are the way they are. |
