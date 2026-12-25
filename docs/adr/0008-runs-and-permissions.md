# 8. Runs and permissions

Date: 2026-12-25

- **Every model call is a row in `core.runs`**, written before the call and closed after it. Without a row there is no call.
- **No text is recorded.** Tokens are what the provider reports, or unknown. They are never estimated.
- **The fields of the request are recorded, its text is not.** They are read where the HTTP client sends the body, so what a library adds by itself is there too. The messages, the system prompt and the headers are left out. A body in an unknown format is not recorded at all.
- **A run left open is `interrupted`.** Only one Jimi process runs at a time, so at start every open run belongs to one that died.
- **Modules get the model, runs and settings through `ModuleContext`**, which raises `PermissionError` unless the manifest asks for `models:use`, `runs:read` or `settings:use`. A module sees only its own runs and settings. Like the schema rule, this catches mistakes, not malice.
