from pathlib import Path

from jimi_sdk import ModuleContext, ModuleManifest

from jimi_module_MODULE_ID.api import create_router


class _Module:
    manifest = ModuleManifest(
        id="MODULE_ID",
        name="MODULE_NAME",
        version="0.1.0",
        sdk_version=">=0.1,<0.2",
    )

    def register(self, context: ModuleContext) -> None:
        context.add_router(create_router(context.database))
        context.add_migrations(Path(__file__).parent / "migrations", schema=self.manifest.id)


module = _Module()
