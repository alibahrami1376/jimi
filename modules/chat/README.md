# Chat

| Path | Contents |
| --- | --- |
| `src/jimi_module_chat/__init__.py` | The manifest, and what the module registers. |
| `src/jimi_module_chat/api.py` | API routes, served under `/api/modules/chat`. |
| `src/jimi_module_chat/answers.py` | Replies that are being written right now. |
| `src/jimi_module_chat/store.py` | The tables, and everything that reads or writes them. |
| `src/jimi_module_chat/usage.py` | Time and tokens of each reply, read from its run. |
| `src/jimi_module_chat/migrations` | Alembic revisions for the `chat` schema. |
| `web/src` | The page. Its text is in `en.json`. |
| `tests`, `web/src/*.test.tsx` | Tests. |

To change the tables, add a revision file next to `0001_conversations.py`. Set its `down_revision` to the revision before it, then run `uv run jimi migrate`. Never edit a revision that has already run.
