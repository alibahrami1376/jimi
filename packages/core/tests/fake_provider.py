"""A local HTTP server that speaks like OpenAI, Anthropic and Gemini. The model name decides."""

import json
import threading
import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, override

SECRET_TEXT = "raw provider text"

ERRORS: dict[str, tuple[int, str]] = {
    "bad-key": (401, "invalid_api_key"),
    "no-such-model": (404, "model_not_found"),
    "too-many": (429, "rate_limit_exceeded"),
    "no-credit": (429, "insufficient_quota"),
    "too-long": (400, "context_length_exceeded"),
    "odd-request": (400, "something_else"),
    "no-temperature": (400, "Unsupported parameter: 'temperature' is not supported."),
    "broken": (500, "server_error"),
}


@dataclass
class Provider:
    address: str
    requests: list[tuple[str, dict[str, str], dict[str, Any]]] = field(
        default_factory=list[tuple[str, dict[str, str], dict[str, Any]]]
    )
    asked: threading.Event = field(default_factory=threading.Event)
    hung_up: threading.Event = field(default_factory=threading.Event)
    """Set when a caller closed its connection in the middle of an answer."""


def _openai(texts: list[str]) -> Iterator[dict[str, Any]]:
    base = {"id": "1", "object": "chat.completion.chunk", "created": 1, "model": "m"}
    for text in texts:
        yield base | {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}
    yield base | {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
    usage = {"prompt_tokens": 7, "completion_tokens": 2, "total_tokens": 9}
    yield base | {"choices": [], "usage": usage}


def _anthropic(texts: list[str]) -> Iterator[dict[str, Any]]:
    message: dict[str, Any] = {
        "id": "1",
        "type": "message",
        "role": "assistant",
        "model": "m",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 7, "output_tokens": 0},
    }
    yield {"type": "message_start", "message": message}
    block = {"type": "text", "text": ""}
    yield {"type": "content_block_start", "index": 0, "content_block": block}
    for text in texts:
        delta = {"type": "text_delta", "text": text}
        yield {"type": "content_block_delta", "index": 0, "delta": delta}
    yield {"type": "content_block_stop", "index": 0}
    yield {
        "type": "message_delta",
        "delta": {"stop_reason": "end_turn", "stop_sequence": None},
        "usage": {"input_tokens": 7, "output_tokens": 2},
    }
    yield {"type": "message_stop"}


def _google(texts: list[str]) -> Iterator[dict[str, Any]]:
    for index, text in enumerate(texts):
        candidate: dict[str, Any] = {"content": {"role": "model", "parts": [{"text": text}]}}
        chunk: dict[str, Any] = {"candidates": [candidate]}
        # Like Gemini, count again from the start in every chunk.
        chunk["usageMetadata"] = {
            "promptTokenCount": 7,
            "candidatesTokenCount": index + 1,
            "totalTokenCount": 8 + index,
        }
        if index == len(texts) - 1:
            candidate["finishReason"] = "STOP"
        yield chunk


@contextmanager
def fake_provider() -> Generator[Provider]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        @override
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            headers = {name.lower(): value for name, value in self.headers.items()}
            provider.requests.append((self.path, headers, body))
            provider.asked.set()
            if "streamGenerateContent" in self.path:
                model, events = self.path.split("models/")[1].split(":")[0], _google
            else:
                model = body["model"]
                events = _anthropic if self.path.endswith("/messages") else _openai

            if model in ERRORS:
                self._send_error(*ERRORS[model])
                return
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("transfer-encoding", "chunked")
            self.send_header("connection", "close")
            self.end_headers()
            if model == "silent":
                self._wait_for_hang_up()
                return
            for event in events(["Hel", "lo"]):
                name = f"event: {event['type']}\n" if "type" in event else ""
                self._send(f"{name}data: {json.dumps(event)}\n\n")
                if "Hel" in str(event) and model in {"drops", "endless"}:
                    if model == "endless":
                        self._wait_for_hang_up()
                    return  # without the closing chunk, so the caller sees a lost connection
            if events is _openai:
                self._send("data: [DONE]\n\n")
            self.wfile.write(b"0\r\n\r\n")

        def _send(self, text: str) -> None:
            data = text.encode()
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()

        def _send_error(self, status: int, code: str) -> None:
            key = self.headers.get("authorization", "")
            error = {"message": f"{SECRET_TEXT} {key} {code}", "code": code, "type": code}
            data = json.dumps({"error": error}).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _wait_for_hang_up(self) -> None:
            for _ in range(100):
                time.sleep(0.05)
                try:
                    self._send("\n")
                except OSError:
                    provider.hung_up.set()
                    return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    provider = Provider(f"http://127.0.0.1:{server.server_address[1]}")
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    try:
        yield provider
    finally:
        server.shutdown()
        server.server_close()
