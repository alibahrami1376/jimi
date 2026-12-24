# 2. The SDK does not know the core

Date: 2026-12-24

Modules depend on `jimi_sdk` only, so the core can change without breaking them.

- `jimi_sdk` holds contracts, not implementations. import-linter fails the build if it imports `jimi_core`, and CI installs and tests it alone.
- It depends on FastAPI because `ModuleContext.add_router` takes an `APIRouter`.
- `ModuleContext` offers only routers and migrations for now. How a module receives `ModelGateway`, `RunReader` and `SettingsStore` is decided when the first module needs them.
- A model stream ends with exactly one `completed`, `failed` or `cancelled` event. Provider errors are events, not exceptions.
