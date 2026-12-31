"""One home for every model call: retries, one time budget, cost, and a log row for every attempt."""
import json
import os
import random
import sys
import time
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

LOG_FILE = Path("logs") / "calls.jsonl"
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic(max_retries=0)

MAX_ATTEMPTS = 4
ATTEMPT_TIMEOUT_S = 20.0
BUDGET_S = 45.0
MIN_USEFUL_S = 5.0
RETRYABLE_STATUS = {408, 409, 429}

PRICES_PER_MTOK = {
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}


class NoText(Exception):
    """The model gave no usable answer: "refusal", "max_tokens" or "empty".

    The same request would fail the same way, so this error is never retried.
    """

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> Decimal | None:
    """The price of one call in dollars, or None when the model's price isn't in the table."""
    price = PRICES_PER_MTOK.get(model)
    if price is None:
        return None
    input_price, output_price = price
    return (input_tokens * input_price + output_tokens * output_price) / Decimal(1_000_000)


def retryable(exc: Exception) -> bool:
    """Decide by status code; no answer at all (timeout, dropped connection) is worth another try."""
    status = getattr(exc, "status_code", None)
    if status is not None:
        return status in RETRYABLE_STATUS or status >= 500
    return isinstance(exc, anthropic.APIConnectionError)


def retry_after(exc: Exception) -> float | None:
    """The wait the server asked for, in seconds, if it named one."""
    response = getattr(exc, "response", None)
    if response is None:
        return None
    try:
        return float(response.headers.get("retry-after", ""))
    except ValueError:
        return None


def backoff(attempt: int) -> float:
    """About 1, 2, 4 seconds, plus a little randomness so clients don't all return at once."""
    return 2 ** (attempt - 1) + random.uniform(0, 0.5)


def describe(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)
    return f"{status} {type(exc).__name__}" if status is not None else type(exc).__name__


def create(request: dict):
    """Try the call until it works, the attempts run out, or the time budget does.

    Returns the response, the attempt number and its latency.
    """
    deadline = time.monotonic() + BUDGET_S
    for attempt in range(1, MAX_ATTEMPTS + 1):
        timeout = min(ATTEMPT_TIMEOUT_S, deadline - time.monotonic())
        start = time.perf_counter()
        try:
            resp = client.with_options(timeout=timeout).messages.create(**request)
        except anthropic.APIError as exc:
            latency = time.perf_counter() - start
            if not retryable(exc) or attempt == MAX_ATTEMPTS:
                log_failure(exc, latency, request, attempt, retrying=False)
                raise
            asked = retry_after(exc)
            wait = asked if asked is not None else backoff(attempt)
            if deadline - time.monotonic() - wait < MIN_USEFUL_S:
                log_failure(exc, latency, request, attempt, retrying=False)
                print(f"attempt {attempt} failed ({describe(exc)}); no time for another try, giving up", file=sys.stderr)
                raise
            log_failure(exc, latency, request, attempt, retrying=True)
            print(f"attempt {attempt} failed ({describe(exc)}); waiting {wait:.1f}s", file=sys.stderr)
            time.sleep(wait)
        else:
            return resp, attempt, time.perf_counter() - start
    raise RuntimeError("unreachable")


def send(messages: list[dict], max_tokens: int = 2000, model: str | None = None, **options):
    """Make the call, log it, print the status line, and return the whole response."""
    request = {"model": model or MODEL, "max_tokens": max_tokens, "messages": messages, **options}
    resp, attempt, latency = create(request)
    log_call(resp, latency, request, attempt)
    cost = cost_usd(resp.model, resp.usage.input_tokens, resp.usage.output_tokens)
    shown = f"${cost:f}" if cost is not None else "unknown"
    print(f"[{resp.stop_reason}] in={resp.usage.input_tokens} out={resp.usage.output_tokens} cost={shown}", file=sys.stderr)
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


def ask_for(form: type[BaseModel], question: str, max_tokens: int = 1024, **options) -> BaseModel:
    """Ask a question and get a filled-in form back, a Pydantic class, instead of free text.

    A cut-off, refused or empty answer raises NoText. One that doesn't fit raises ValidationError.
    """
    schema = {"type": "json_schema", "schema": form.model_json_schema()}
    reply = ask(question, max_tokens=max_tokens, output_config={"effort": "low", "format": schema}, **options)
    return form.model_validate_json(reply)


def ask_with_sources(
    question: str,
    documents: list[tuple[str, str]],
    max_tokens: int = 400,
    model: str | None = None,
    **options,
) -> list[tuple[str, list[tuple[int, str]]]]:
    """Send documents with citations on, then the question, and return the answer in parts.

    documents is a list of (title, text). Each part is its text and its sources, as
    (document_index, cited_text); the index counts from 0, and a part may have no source.
    """
    content = [
        {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": text},
            "title": title,
            "citations": {"enabled": True},
        }
        for title, text in documents
    ]
    messages = [{"role": "user", "content": [*content, {"type": "text", "text": question}]}]
    resp = send(messages, max_tokens=max_tokens, model=model, **options)
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise NoText(resp.stop_reason)
    parts = [
        (block.text, [(cite.document_index, cite.cited_text) for cite in block.citations or []])
        for block in resp.content
        if block.type == "text"
    ]
    if not "".join(text for text, _ in parts).strip():
        raise NoText("empty")
    return parts


def settings_of(request: dict) -> dict:
    options = {k: v for k, v in request.items() if k not in ("model", "messages")}
    return {**options, "n_messages": len(request["messages"])}


def write_row(row: dict) -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def log_call(resp, latency: float, request: dict, attempt: int) -> None:
    cost = cost_usd(resp.model, resp.usage.input_tokens, resp.usage.output_tokens)
    write_row(
        {
            "ts": datetime.now(UTC).isoformat(),
            "ok": True,
            "model": resp.model,
            "settings": settings_of(request),
            "attempt": attempt,
            "stop_reason": resp.stop_reason,
            "input_tokens": resp.usage.input_tokens,
            "output_tokens": resp.usage.output_tokens,
            "thinking_tokens": getattr(getattr(resp.usage, "output_tokens_details", None), "thinking_tokens", None),
            "block_types": [b.type for b in resp.content],
            "tools_called": [b.name for b in resp.content if b.type == "tool_use"],
            "latency_s": round(latency, 3),
            "cost_usd": f"{cost:f}" if cost is not None else None,
        }
    )


def log_failure(exc: Exception, latency: float, request: dict, attempt: int, retrying: bool) -> None:
    write_row(
        {
            "ts": datetime.now(UTC).isoformat(),
            "ok": False,
            "model": request["model"],
            "settings": settings_of(request),
            "attempt": attempt,
            "status": getattr(exc, "status_code", None),
            "error": type(exc).__name__,
            "message": str(exc)[:300],
            "latency_s": round(latency, 3),
            "retrying": retrying,
        }
    )
