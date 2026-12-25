from pathlib import Path

from jimi_sdk import ModuleContext, ModuleManifest

from jimi_module_chat.answers import Answers
from jimi_module_chat.api import create_router
from jimi_module_chat.store import Store


class _Module:
    manifest = ModuleManifest(
        id="chat",
        name="Chat",
        version="0.1.0",
        sdk_version=">=0.1,<0.2",
        permissions=frozenset({"models:use", "runs:read"}),
    )

    def register(self, context: ModuleContext) -> None:
        store = Store(context.database)
        answers = Answers(store, context.models, context.runs)
        context.add_router(create_router(store, answers, context.models, context.runs))
        context.add_migrations(Path(__file__).parent / "migrations", schema=self.manifest.id)


module = _Module()
