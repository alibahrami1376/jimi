# 4. Modules

Date: 2026-12-25

- **Found, not listed.** The server finds modules through the `jimi.modules` entry point group. The web build finds `modules/*/web/src/index.tsx`. Neither the core nor the shell names a module.
- **One folder per module** holds its server and web parts, so adding or removing it is one step.
- **The id is also the schema name and the URL.** That keeps ids unique across all three, and is why `core`, `public`, `information_schema` and `pg_*` are refused.
- **A broken module is marked, not raised.** Its error is a fixed code that the web page puts into words; the log has the details. If two packages use one id, neither runs, because picking one would depend on install order.
- **A module may add a card to Home.** The shell frames it, keeps a crash inside it, and lets it open the module's own page at one item. Home knows no module by name.
- **Switching off works at once.** Each module is a mounted app behind a gate that answers 404. A module is on until it is switched off, and only switched modules have a row in `core.modules`. The state is cached in memory, so Jimi must run as one process.
- **Migrations stay in their schema.** A run that adds or removes a table anywhere else is rolled back. This catches mistakes, not malice: modules are trusted code in the same process.
- **Boundaries are checked.** `scripts/check_boundaries.py` (Python) and an ESLint rule (web) stop modules from importing the core, the shell or each other. Tests get the running app from `modules/conftest.py`.
