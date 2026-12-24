# 3. Database

Date: 2026-12-24

- **One schema per owner.** The core uses the `core` schema, and its Alembic version table is inside it, so each module can later migrate its own schema independently.
- **The first migration creates no tables.** Tables arrive with the features that use them.
- **The app starts without a database.** `/api/health` then answers 503 within about two seconds, so the page can say what is wrong.
- **The password stays hidden.** It is a secret in settings, is left out of validation errors, and is replaced in every log line, tracebacks included.
- **Tests need a database named `*_test`**, set through its own variable. They never fall back to `DATABASE_URL`.
