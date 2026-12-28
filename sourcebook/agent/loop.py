"""An agent: Claude searches, reads what it has found, and decides what comes next.

uv run python -m sourcebook --team --agent "Customers can't pay. Who do I call?"
"""
import sys
from pathlib import Path

import yaml

from llm.client import NoText, run_tool, send
from sourcebook.search import search

PROMPT = yaml.safe_load(Path("prompts/agent.yaml").read_text(encoding="utf-8"))
STEPS = 8
SEARCH = {
    "name": "search_docs",
    "description": "Searches all documents and gives back the five best chunks. "
    "Use the words that the documents would use. "
    "Search as often as you need, also for a name that you've just read.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
}


def with_citations(chunk: dict) -> dict:
    return {
        "type": "search_result",
        "source": chunk["page"],
        "title": chunk["page"],
        "content": [{"type": "text", "text": chunk["text"]}],
        "citations": {"enabled": True},
    }


def parts_of(reply) -> list[tuple[str, list[tuple[str, str]]]]:
    texts = [block for block in reply.content if block.type == "text"]
    if reply.stop_reason != "end_turn" or not "".join(block.text for block in texts).strip():
        raise NoText(f"stop reason: {reply.stop_reason}")
    return [
        (block.text, [(cite.source, cite.cited_text) for cite in block.citations or [] if hasattr(cite, "source")])
        for block in texts
    ]


def research(question: str, team: bool = False, show: bool = False) -> list[tuple[str, list[tuple[str, str]]]]:
    def search_docs(query: str) -> list[dict] | str:
        if show:
            print(f"searching: {query}", file=sys.stderr)
        found = search(query, team=team)
        return [with_citations(chunk) for chunk in found] or "Nothing found."

    tools = {"search_docs": search_docs}
    messages: list[dict] = [{"role": "user", "content": question}]
    for _ in range(STEPS):
        reply = send(
            messages,
            max_tokens=PROMPT["max_tokens"],
            model=PROMPT.get("model"),
            system=PROMPT["system"],
            tools=[SEARCH],
            output_config={"effort": PROMPT["effort"]},
        )
        if reply.stop_reason != "tool_use":
            return parts_of(reply)
        calls = [block for block in reply.content if block.type == "tool_use"]
        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": [run_tool(tools, call) for call in calls]})
    raise NoText(f"no answer after {STEPS} steps")
