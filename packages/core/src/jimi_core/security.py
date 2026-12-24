"""The API has no login, so only pages served from this computer may call it."""

from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def is_allowed(headers: Headers) -> bool:
    host = headers.get("host", "")
    try:
        # An unexpected name here means DNS rebinding: a foreign site pointing at 127.0.0.1.
        if urlsplit(f"//{host}").hostname not in ALLOWED_HOSTS:
            return False
        origin = headers.get("origin")
        if origin is not None and urlsplit(origin).netloc != host:
            return False
    except ValueError:
        return False
    # Browsers send this even where they leave Origin out. "none" is a typed address.
    return headers.get("sec-fetch-site", "none") in {"same-origin", "none"}


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan" or is_allowed(Headers(scope=scope)):
            await self._app(scope, receive, send)
        elif scope["type"] == "websocket":
            await WebSocketClose()(scope, receive, send)
        else:
            await JSONResponse({"detail": "Forbidden"}, 403)(scope, receive, send)
