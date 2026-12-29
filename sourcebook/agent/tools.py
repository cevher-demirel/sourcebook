"""The agent's tools. Claude only sees each one's card, and the card is made from the function itself."""
import inspect
import json
import sys
from pathlib import Path

from sourcebook.agent.messages import send_message
from sourcebook.agent.schedule import on_call_today
from sourcebook.search import search

LOG = Path("logs/tools.jsonl")
ASK_FIRST = {"send_message"}
NO = "The user said no, so nothing was sent."


def as_source(name: str, *texts: str) -> dict:
    return {
        "type": "search_result",
        "source": name,
        "title": name,
        "content": [{"type": "text", "text": text} for text in texts],
        "citations": {"enabled": True},
    }


def tools_for(team: bool) -> list:
    def search_docs(query: str) -> list[dict]:
        """Searches all documents and gives back the five best chunks.

        Use the words that the documents would use. Search as often as you need, also for a name
        that you've just read.
        """
        return [as_source(chunk["page"], chunk["text"]) for chunk in search(query, team=team)]

    return [search_docs, on_call_today, send_message] if team else [search_docs]


def card_of(function) -> dict:
    arguments = list(inspect.signature(function).parameters)
    schema = {
        "type": "object",
        "properties": {name: {"type": "string"} for name in arguments},
        "required": arguments,
    }
    return {"name": function.__name__, "description": inspect.getdoc(function), "input_schema": schema}


def _log(line: dict) -> None:
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")


def allowed(call, ask) -> bool:
    return call.name not in ASK_FIRST or bool(ask and ask(call.name, call.input))


def run(tools: list, call, show: bool = False, ask=None) -> dict:
    result, problem = {"type": "tool_result", "tool_use_id": call.id}, None
    try:
        if not allowed(call, ask):
            problem = NO
        else:
            found = {tool.__name__: tool for tool in tools}[call.name](**call.input)
            if isinstance(found, str):
                found = [as_source(call.name, found)]
            result["content"] = found or "Nothing found."
    except Exception as error:  # noqa: BLE001
        problem = f"{type(error).__name__}: {error}"
    if problem:
        result |= {"content": problem, "is_error": True}
    _log({"tool": call.name, "input": call.input, "error": problem})
    if show:
        words = ", ".join(str(word) for word in call.input.values())
        print(f"{call.name}: {words}" + (f"  -> {problem}" if problem else ""), file=sys.stderr)
    return result
