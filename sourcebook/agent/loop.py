"""An agent with a budget. Claude decides what comes next, and my code decides when it's enough.

uv run python -m sourcebook --team --agent "Customers can't pay. Who do I call?"
uv run python -m sourcebook.agent.trace   (what has it done?)
"""
import time
from pathlib import Path
from uuid import uuid4

import yaml

from llm.client import NoText, send
from sourcebook.agent import trace
from sourcebook.agent.tools import card_of, run, tools_for
from warmups.compare import PRICES

PROMPT = yaml.safe_load(Path("prompts/agent.yaml").read_text(encoding="utf-8"))
LAST_WORD = Path("prompts/last_word.md")
LIMITS = {"steps": 10, "cents": 1, "seconds": 30}


def price(reply) -> float:
    cost_in, cost_out = PRICES[reply.model]
    return (reply.usage.input_tokens * cost_in + reply.usage.output_tokens * cost_out) / 10_000


def reached(used: dict) -> str | None:
    return next((name for name in LIMITS if used[name] >= LIMITS[name]), None)


def parts_of(reply) -> list[tuple[str, list[tuple[str, str]]]]:
    texts = [block for block in reply.content if block.type == "text"]
    if reply.stop_reason != "end_turn" or not "".join(block.text for block in texts).strip():
        raise NoText(f"stop reason: {reply.stop_reason}")
    return [
        (block.text, [(cite.source, cite.cited_text) for cite in block.citations or [] if hasattr(cite, "source")])
        for block in texts
    ]


def research(
    question: str, team: bool = False, show: bool = False, ask=None
) -> list[tuple[str, list[tuple[str, str]]]]:
    tools, this_run = tools_for(team), uuid4().hex
    cards = [card_of(tool) for tool in tools]
    messages: list[dict] = [{"role": "user", "content": question}]
    used = {"steps": 0, "cents": 0.0, "seconds": 0.0}
    while True:
        used["steps"] += 1
        limit, options = reached(used), {}
        if limit:
            messages.append({"role": "user", "content": LAST_WORD.read_text(encoding="utf-8")})
            options = {"tool_choice": {"type": "none"}}
        start = time.monotonic()
        reply = send(
            messages,
            max_tokens=PROMPT["max_tokens"],
            model=PROMPT.get("model"),
            system=PROMPT["system"],
            tools=cards,
            output_config={"effort": PROMPT["effort"]},
            **options,
        )
        seconds = time.monotonic() - start
        calls = [] if limit else [block for block in reply.content if block.type == "tool_use"]
        results = [run(tools, call, show, ask) for call in calls]
        cents = price(reply)
        stopped = None if calls else limit or reply.stop_reason
        trace.write(this_run, question, calls, results, cents=cents, seconds=seconds, stopped=stopped)
        if not calls:
            return parts_of(reply)
        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": results})
        used["cents"] += cents
        used["seconds"] += seconds
