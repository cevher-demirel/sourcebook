"""An agent: Claude asks for a tool, reads what comes back, and decides what comes next.

uv run python -m sourcebook --team --agent "Customers can't pay. Who do I call?"
"""
from pathlib import Path

import yaml

from llm.client import NoText, send
from sourcebook.agent.tools import card_of, run, tools_for

PROMPT = yaml.safe_load(Path("prompts/agent.yaml").read_text(encoding="utf-8"))
STEPS = 8


def parts_of(reply) -> list[tuple[str, list[tuple[str, str]]]]:
    texts = [block for block in reply.content if block.type == "text"]
    if reply.stop_reason != "end_turn" or not "".join(block.text for block in texts).strip():
        raise NoText(f"stop reason: {reply.stop_reason}")
    return [
        (block.text, [(cite.source, cite.cited_text) for cite in block.citations or [] if hasattr(cite, "source")])
        for block in texts
    ]


def research(question: str, team: bool = False, show: bool = False) -> list[tuple[str, list[tuple[str, str]]]]:
    tools = tools_for(team)
    cards = [card_of(tool) for tool in tools]
    messages: list[dict] = [{"role": "user", "content": question}]
    for _ in range(STEPS):
        reply = send(
            messages,
            max_tokens=PROMPT["max_tokens"],
            model=PROMPT.get("model"),
            system=PROMPT["system"],
            tools=cards,
            output_config={"effort": PROMPT["effort"]},
        )
        if reply.stop_reason != "tool_use":
            return parts_of(reply)
        calls = [block for block in reply.content if block.type == "tool_use"]
        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": [run(tools, call, show) for call in calls]})
    raise NoText(f"no answer after {STEPS} steps")
