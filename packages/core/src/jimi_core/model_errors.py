"""Turns whatever a provider's library raises into a small set of safe errors."""

from collections.abc import Iterator

import httpx2
from jimi_sdk import ModelErrorCode, ModelFailed, OptionName

MESSAGES = {
    ModelErrorCode.NOT_CONFIGURED: "No model is connected.",
    ModelErrorCode.MISSING_KEY: "The key for this connection is not set.",
    ModelErrorCode.WRONG_KEY: "The provider refused the key.",
    ModelErrorCode.OPENAI_KEY_NOT_USED: (
        "A custom address uses OPENAI_COMPATIBLE_API_KEY, which is not set."
    ),
    ModelErrorCode.UNKNOWN_MODEL: "The provider does not know this model.",
    ModelErrorCode.RATE_LIMITED: "The provider received too many requests.",
    ModelErrorCode.NO_CREDIT: "The provider account has no credit left.",
    ModelErrorCode.TOO_LONG: "The conversation is too long for this model.",
    ModelErrorCode.REJECTED: "The provider rejected the request.",
    ModelErrorCode.OPTION_NOT_ACCEPTED: "The model does not accept one of the settings.",
    ModelErrorCode.NETWORK: "The connection to the provider was lost.",
    ModelErrorCode.TIMEOUT: "The provider took too long to answer.",
    ModelErrorCode.PROVIDER_ERROR: "The provider had an error.",
    ModelErrorCode.INTERNAL: "Jimi could not make the call.",
}

# Words that only tell similar errors apart. The provider's text itself is never passed on.
NO_CREDIT = ("insufficient_quota", "credit balance", "billing_error")
TOO_LONG = (
    "context_length_exceeded",
    "prompt is too long",
    "maximum context length",
    "maximum number of tokens",
)
WRONG_KEY = ("api_key_invalid", "api key not valid", "invalid_api_key")


def failed(code: ModelErrorCode, options: tuple[OptionName, ...] = ()) -> ModelFailed:
    return ModelFailed(code=code, message=MESSAGES[code], options=options)


def _chain(error: BaseException | None) -> Iterator[BaseException]:
    seen: set[int] = set()
    while error and id(error) not in seen:
        seen.add(id(error))
        yield error
        error = error.__cause__ or error.__context__


def http_status(error: BaseException) -> int | None:
    for link in _chain(error):
        for name in ("status_code", "code"):
            value = getattr(link, name, None)
            if isinstance(value, int) and 400 <= value < 600:
                return value
    return None


def error_text(error: BaseException) -> str:
    """Only for looking for words. It may quote the key or the conversation."""
    return " ".join(str(link) for link in _chain(error))


def classify(error: BaseException) -> ModelErrorCode:
    chain = list(_chain(error))
    text = error_text(error).lower()
    status = http_status(error)
    if status is not None:
        if any(word in text for word in NO_CREDIT) or status == 402:
            return ModelErrorCode.NO_CREDIT
        if any(word in text for word in TOO_LONG) or status == 413:
            return ModelErrorCode.TOO_LONG
        if status in {401, 403} or any(word in text for word in WRONG_KEY):
            return ModelErrorCode.WRONG_KEY
        if status == 404:
            return ModelErrorCode.UNKNOWN_MODEL
        if status == 429:
            return ModelErrorCode.RATE_LIMITED
        if status in {408, 504}:
            return ModelErrorCode.TIMEOUT
        return ModelErrorCode.REJECTED if status < 500 else ModelErrorCode.PROVIDER_ERROR
    if any(isinstance(link, (TimeoutError, httpx2.TimeoutException)) for link in chain):
        return ModelErrorCode.TIMEOUT
    if any(isinstance(link, (OSError, httpx2.TransportError)) for link in chain):
        return ModelErrorCode.NETWORK
    return ModelErrorCode.PROVIDER_ERROR
