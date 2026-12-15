"""One home for every model call. Each call is logged to logs/calls.jsonl."""
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

LOG_FILE = Path("logs") / "calls.jsonl"
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()


class NoText(Exception):
    """The model gave no usable answer: "refusal", "max_tokens" or "empty".

    The same request would fail the same way, so this error is never retried.
    """

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def send(messages: list[dict], max_tokens: int = 400, model: str | None = None, **options):
    """Make the call, log it, print the status line, and return the whole response."""
    start = time.perf_counter()
    resp = client.messages.create(
        model=model or MODEL,
        max_tokens=max_tokens,
        messages=messages,
        **options,
    )
    latency = time.perf_counter() - start
    log_call(resp, latency, {"max_tokens": max_tokens, "n_messages": len(messages), **options})
    print(f"[{resp.stop_reason}] in={resp.usage.input_tokens} out={resp.usage.output_tokens}")
    return resp


def chat(
    messages: list[dict],
    max_tokens: int = 400,
    strict: bool = True,
    model: str | None = None,
    **options,
) -> str:
    """Send a whole conversation and return the model's text.

    Strict by default: a cut-off or refused answer raises NoText. Pass strict=False
    to get cut-off text on purpose. An empty answer always raises.
    """
    resp = send(messages, max_tokens=max_tokens, model=model, **options)
    if strict and resp.stop_reason in ("refusal", "max_tokens"):
        raise NoText(resp.stop_reason)
    text = "".join(b.text for b in resp.content if b.type == "text")
    if not text.strip():
        raise NoText("empty")
    return text


def ask(prompt: str, max_tokens: int = 400, strict: bool = True, **options) -> str:
    """Send a single question: a conversation with one message in it."""
    return chat(
        [{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        strict=strict,
        **options,
    )


def log_call(resp, latency: float, settings: dict) -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    row = {
        "ts": datetime.now(UTC).isoformat(),
        "model": resp.model,
        "settings": settings,
        "stop_reason": resp.stop_reason,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "thinking_tokens": getattr(getattr(resp.usage, "output_tokens_details", None), "thinking_tokens", None),
        "block_types": [b.type for b in resp.content],
        "latency_s": round(latency, 3),
    }
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
