import logging
import sys

from jimi_core.logs import RedactingFormatter


def test_password_is_removed_from_messages_and_tracebacks() -> None:
    try:
        raise ValueError("cannot use p@ss/word")
    except ValueError:
        record = logging.LogRecord(
            "x", logging.ERROR, "", 0, "url %s", ("db://u:p%40ss%2Fword@h",), sys.exc_info()
        )
    text = RedactingFormatter(["p@ss/word"]).format(record)
    assert "p@ss/word" not in text
    assert "p%40ss%2Fword" not in text
    assert text.count("***") >= 2


def test_empty_password_changes_nothing() -> None:
    record = logging.LogRecord("x", logging.INFO, "", 0, "hello", None, None)
    assert RedactingFormatter([""]).format(record).endswith("hello")
