import logging
from collections.abc import Iterable
from urllib.parse import quote, quote_plus

from sqlalchemy import URL


class RedactingFormatter(logging.Formatter):
    """Replaces secrets in the finished text, tracebacks included."""

    def __init__(self, secrets: Iterable[str]) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s: %(message)s")
        forms = {form for s in secrets if s for form in (s, quote(s, safe=""), quote_plus(s))}
        self._secrets = sorted(forms, key=len, reverse=True)

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text


def configure_logging(url: URL) -> None:
    """Send every log, Uvicorn's included, through one handler that hides the password."""
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter([url.password or ""]))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
