"""One home for every model call. Each call is logged to logs/calls.jsonl."""
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()  # must run before MODEL is read

LOG_FILE = Path("logs") / "calls.jsonl"
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment


class NoText(Exception):
    """The model gave no usable answer. The same request would fail the same way."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason  # "refusal" | "max_tokens" | "empty"


def ask(prompt: str, max_tokens: int = 400, strict: bool = True, **options) -> str:
    """Return the model's text. Strict by default: a cut-off or refused answer raises NoText.

    Pass strict=False to get cut-off text on purpose. An empty answer always raises.
    """
    start = time.perf_counter()
    resp = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
        **options,
    )
    latency = time.perf_counter() - start
    log_call(resp, latency)

    print(f"[{resp.stop_reason}] in={resp.usage.input_tokens} out={resp.usage.output_tokens}")

    if strict and resp.stop_reason in ("refusal", "max_tokens"):
        raise NoText(resp.stop_reason)  # declined, or cut off mid-answer
    text = "".join(b.text for b in resp.content if b.type == "text")
    if not text.strip():
        raise NoText("empty")  # never pass an empty answer off as real
    return text


def log_call(resp, latency: float) -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    row = {
        "ts": datetime.now(UTC).isoformat(),
        "model": resp.model,
        "stop_reason": resp.stop_reason,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "latency_s": round(latency, 3),
    }
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
