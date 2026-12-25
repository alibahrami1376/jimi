"""Adds to each reply the run that made it."""

import logging
from collections.abc import Iterable

from jimi_sdk import RunReader, RunStatus

from jimi_module_chat.store import Message, MessageState

logger = logging.getLogger(__name__)


async def attach_runs(runs: RunReader, messages: Iterable[Message]) -> None:
    """Set ``run`` on every reply that has ended, with one query for all of them."""
    ended = {
        message.run_id: message
        for message in messages
        if message.run_id and message.state is not MessageState.ANSWERING
    }
    try:
        found = await runs.get_many(ended.keys())
    except Exception as error:
        # The conversation is worth showing without it.
        logger.error("The runs could not be read: %s", type(error).__name__)
        return
    for id, run in found.items():
        if run.status is RunStatus.RUNNING:
            # Its reply has ended, so Jimi was stopped before it could close the run.
            run = run.model_copy(update={"status": RunStatus.INTERRUPTED})
        ended[id].run = run
