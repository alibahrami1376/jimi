"""The options of a request: how each provider names and limits them, and who refused one.

The limits are the ones in the providers' API references. Which model accepts which option is not
listed here, because that changes with every new model. The provider says so when asked.
"""

import re
from typing import Any

from jimi_sdk import GenerationOptions, OptionName, OptionRule

from jimi_core.connections import ConnectionType

RULES: dict[ConnectionType, tuple[OptionRule, ...]] = {
    ConnectionType.OPENAI: (
        OptionRule(option="temperature", name="temperature", maximum=2),
        OptionRule(option="top_p", name="top_p", maximum=1),
        OptionRule(option="max_tokens", name="max_completion_tokens"),
        OptionRule(option="stop", name="stop", max_items=4),
    ),
    # Every server has limits of its own.
    ConnectionType.OPENAI_COMPATIBLE: (
        OptionRule(option="temperature", name="temperature"),
        OptionRule(option="top_p", name="top_p", maximum=1),
        OptionRule(option="max_tokens", name="max_completion_tokens"),
        OptionRule(option="stop", name="stop"),
    ),
    ConnectionType.ANTHROPIC: (
        OptionRule(option="temperature", name="temperature", maximum=1),
        OptionRule(option="top_p", name="top_p", maximum=1),
        OptionRule(option="max_tokens", name="max_tokens", note="always_sent"),
        OptionRule(option="stop", name="stop_sequences"),
    ),
    ConnectionType.GOOGLE: (
        OptionRule(
            option="temperature",
            name="generationConfig.temperature",
            maximum=2,
            note="ignored_by_some",
        ),
        OptionRule(option="top_p", name="generationConfig.topP", maximum=1, note="ignored_by_some"),
        OptionRule(option="max_tokens", name="generationConfig.maxOutputTokens"),
        OptionRule(option="stop", name="generationConfig.stopSequences", max_items=5),
    ),
    ConnectionType.TEST: (),
}

# The names that LangChain's models take.
ARGUMENTS = {
    ConnectionType.OPENAI: {"max_tokens": "max_completion_tokens"},
    ConnectionType.OPENAI_COMPATIBLE: {"max_tokens": "max_completion_tokens"},
    ConnectionType.GOOGLE: {"max_tokens": "max_output_tokens"},
}

# How errors speak of them.
WORDS: dict[OptionName, str] = {
    "temperature": r"temperature",
    "top_p": r"top_?p",
    "max_tokens": r"max_(completion_|output_)?tokens|maxoutputtokens",
    "stop": r"stop_?sequences?|['\"`]stop['\"`]",
}


def chosen(options: GenerationOptions) -> dict[OptionName, Any]:
    """Only the options that are set."""
    values: dict[OptionName, Any] = {
        "temperature": options.temperature,
        "top_p": options.top_p,
        "max_tokens": options.max_tokens,
        "stop": list(options.stop) or None,
    }
    return {name: value for name, value in values.items() if value is not None}


def arguments(type: ConnectionType, options: GenerationOptions) -> dict[str, Any]:
    names = ARGUMENTS.get(type, {})
    return {names.get(name, name): value for name, value in chosen(options).items()}


def beyond_limits(type: ConnectionType, options: GenerationOptions) -> tuple[OptionName, ...]:
    values = chosen(options)
    return tuple(
        rule.option
        for rule in RULES[type]
        if rule.option in values
        and (
            (rule.maximum is not None and values[rule.option] > rule.maximum)
            or (rule.max_items is not None and len(values[rule.option]) > rule.max_items)
        )
    )


def named_in(text: str, options: GenerationOptions) -> tuple[OptionName, ...]:
    """Which of the options that were set an error speaks of."""
    return tuple(name for name in chosen(options) if re.search(WORDS[name], text, re.IGNORECASE))
