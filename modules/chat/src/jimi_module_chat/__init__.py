from pathlib import Path

from jimi_sdk import ModuleContext, ModuleManifest

from jimi_module_chat.answers import Answers
from jimi_module_chat.api import create_router
from jimi_module_chat.store import Store
from jimi_module_chat.usage import UsageReader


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
        usage = UsageReader(context.runs)
        answers = Answers(store, context.models, usage)
        context.add_router(create_router(store, answers, context.models, usage))
        context.add_migrations(Path(__file__).parent / "migrations", schema=self.manifest.id)


module = _Module()
