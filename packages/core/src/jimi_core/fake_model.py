"""A built-in model for tests and for trying Jimi without a key. It calls nobody."""

import asyncio
import re
from collections.abc import AsyncIterator
from typing import Any, override

import httpx2
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGenerationChunk, ChatResult

ANSWER = """This is the **test model**. It repeats your message and understands nothing.

این یک پاسخ آزمایشی است و کلمهٔ `code` در وسط متن فارسی می‌آید.

```python
def greet(name: str) -> str:
    return f"Hello, {name}"
```

You wrote:

"""


class TestModel(BaseChatModel):
    """Always gives the same answer to the same message.

    The model name picks a scenario: ``slow`` leaves time to press Stop, ``error`` loses the
    connection midway, and any other name answers normally.
    """

    scenario: str

    @property
    @override
    def _llm_type(self) -> str:
        return "jimi-test"

    @override
    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        raise NotImplementedError("The test model only streams.")

    @override
    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        words = re.findall(r"\s*\S+|\s+$", ANSWER + str(messages[-1].text))
        for index, word in enumerate(words):
            await asyncio.sleep(0.3 if self.scenario == "slow" else 0.02)
            if self.scenario == "error" and index == 8:
                raise httpx2.ReadError("The test model lost its connection on purpose.")
            yield ChatGenerationChunk(message=AIMessageChunk(content=word))
        # No token counts: nothing was counted, and Jimi never makes numbers up.
        yield ChatGenerationChunk(
            message=AIMessageChunk(content="", response_metadata={"finish_reason": "stop"})
        )
