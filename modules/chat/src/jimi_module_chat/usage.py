"""What each reply took, read from the run that made it."""

import logging
from collections.abc import Iterable

from jimi_sdk import RunReader

from jimi_module_chat.store import Message, MessageState, Usage

logger = logging.getLogger(__name__)


class UsageReader:
    def __init__(self, runs: RunReader) -> None:
        self._runs = runs

    async def fill(self, messages: Iterable[Message]) -> None:
        """Set ``usage`` on every reply that has ended, with one query for all of them."""
        ended = {
            message.run_id: message
            for message in messages
            if message.run_id and message.state is not MessageState.ANSWERING
        }
        try:
            runs = await self._runs.get_many(ended.keys())
        except Exception as error:
            # The conversation is worth showing without it.
            logger.error("The runs could not be read: %s", type(error).__name__)
            return
        for id, run in runs.items():
            ended[id].usage = Usage(
                duration_ms=run.duration_ms,
                input_tokens=run.input_tokens,
                output_tokens=run.output_tokens,
            )
