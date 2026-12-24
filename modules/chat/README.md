# Chat

| Path | Contents |
| --- | --- |
| `src/jimi_module_chat/__init__.py` | The manifest, and what the module registers. |
| `src/jimi_module_chat/api.py` | API routes, served under `/api/modules/chat`. |
| `src/jimi_module_chat/migrations` | Alembic revisions for the `chat` schema. |
| `web/src/index.tsx` | The page, the Home card, and their text in `en.json`. |
| `tests`, `web/src/*.test.tsx` | Tests. |

To change the tables, add a revision file next to `0001_first.py`. Set its `down_revision` to the revision before it, then run `uv run jimi migrate`. Never edit a revision that has already run.
