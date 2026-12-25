# 10. Running and testing the whole app

Date: 2026-12-25

- **One command starts both servers**, `corepack pnpm dev`. There is no separate production mode in this version.
- **Our own script restarts the API**, not uvicorn's `--reload`. On Windows that sends Ctrl+C to the whole console, which also stopped the web page and the command itself.
- **On Windows the API is ended, not asked to stop,** when Python code changes. A reply that is being written then becomes interrupted. The next start closes its run.
- **One end-to-end test covers the main path** in a real browser: the model settings, a streamed, a stopped and a failed reply, a reload, and switching Chat off and on. Details stay in the faster tests.
- **It uses a browser that is already there**, Edge on Windows and Chrome in CI, so nothing is downloaded.
- **It uses the test model and `TEST_DATABASE_URL`**, on ports of its own, so it costs nothing and leaves a running Jimi alone.
