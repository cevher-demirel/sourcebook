"""The help desk for new colleagues. It knows our handbook, and it can order what they need.

uv run python -m warmups.helpdesk "How many days of vacation do I get?"
uv run python -m warmups.helpdesk check (how often does it know the answer?)
uv run python -m warmups.helpdesk server (so that other AI apps can use it, too)
"""

import csv
import re
import sys
from datetime import date
from inspect import signature
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from mcp.server import MCPServer

load_dotenv()
PAGES, STOCK = Path("samples/handbook"), Path("samples/stock.csv")
QUESTIONS, ORDERS = Path("samples/helpdesk_questions.txt"), Path("logs/orders.txt")
SYSTEM = """You are the help desk for new colleagues. Use your tools, and answer in a few sentences.
Always check what's left before you order something."""
client = anthropic.Anthropic(timeout=60)
CHAT = []  # what was said before, so that people can ask follow-up questions


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{4,}", text.lower()))  # "the" and "is" are on every page


def get(q: str) -> str:
    """Gets the data."""
    pages = {page.stem: page.read_text() for page in PAGES.glob("*.md")}
    best = sorted(pages, key=lambda name: -len(words(q) & words(pages[name])))[:2]
    return "\n\n".join(f"{name}: {pages[name]}" for name in best)


def left(item: str) -> str:
    """How many of an item are left."""
    with STOCK.open() as file:
        return {row["item"]: row["left"] for row in csv.DictReader(file)}[item]


def order(item: str, name: str) -> str:
    """Orders an item for a colleague."""
    ORDERS.parent.mkdir(exist_ok=True)
    with ORDERS.open("a") as file:
        file.write(f"{date.today()} {item} for {name}\n")
    return f"Ordered: {item} for {name}"


TOOLS = {"get": get, "left": left, "order": order}
CARDS = [
    {
        "name": name,
        "description": tool.__doc__,
        "input_schema": {
            "type": "object",
            "properties": {word: {"type": "string"} for word in signature(tool).parameters},
            "required": list(signature(tool).parameters),
        },
    }
    for name, tool in TOOLS.items()
]


def use(call) -> dict:
    """Runs the tool that Claude wants."""
    result = {"type": "tool_result", "tool_use_id": call.id}
    try:
        return result | {"content": TOOLS[call.name](**call.input)}
    except Exception:
        return result | {"content": "Error", "is_error": True}


def answer(question: str) -> str:
    """Claude looks things up until it knows the answer."""
    CHAT.append({"role": "user", "content": question})
    for _ in range(2):  # so that it never runs forever
        reply = client.messages.create(
            model="claude-haiku-5-5", max_tokens=2000, system=SYSTEM, tools=CARDS, messages=CHAT
        )
        CHAT.append({"role": "assistant", "content": reply.content})
        calls = [block for block in reply.content if block.type == "tool_use"]
        if not calls:
            return "".join(block.text for block in reply.content if block.type == "text")
        CHAT.append({"role": "user", "content": [use(call) for call in calls]})
    return "I don't know."


def check() -> None:
    rows = [line.split(" | ") for line in QUESTIONS.read_text().splitlines()]
    known = sum(bool(answer(question)) for needs, question in rows)
    print(f"It knows the answer: {known} of {len(rows)}")


def serve() -> None:
    server = MCPServer("helpdesk", instructions="The help desk of our company.")
    for tool in TOOLS.values():
        server.add_tool(tool)
    server.run(transport="stdio")


if __name__ == "__main__":
    asked = " ".join(sys.argv[1:])
    {"check": check, "server": serve}.get(asked, lambda: print(answer(asked)))()
