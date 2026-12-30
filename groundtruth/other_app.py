"""A small AI app that knows nothing about Sourcebook. It starts your server, reads what it says
about itself, and answers ten questions. How often does it name a page that really has the answer?

uv run python -m groundtruth.other_app (about half a minute, and less than a cent)
uv run python -m groundtruth.other_app "How big can a Secret be?" (one question, and its answer)
uv run python -m groundtruth.other_app --team "Customers can't pay. Who do I call?"
uv run python -m groundtruth.other_app --settings (the settings for a real AI app)
"""

import asyncio
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

from llm.client import send
from warmups.compare import PRICES

QUESTIONS, ADDRESSES = Path("groundtruth/questions.txt"), Path("data/addresses.json")
RESULTS = Path("groundtruth/other_app.json")
MOST = 6  # calls to Claude for one question


def questions() -> list[tuple[str, set[str]]]:
    """The first ten questions, each with the addresses of the pages that have the answer."""
    addresses, found = json.loads(ADDRESSES.read_text()), []
    for line in QUESTIONS.read_text().splitlines():
        if "|" in line and not line.startswith("#"):
            pages, question = line.split("|", 1)
            right = {addresses.get(page.strip(), page.strip()) for page in pages.split(",")}
            found.append((question.strip(), right))
    return found[:10]


async def ask(app: Client, tools: list[dict], question: str, show: bool = False) -> dict:
    """The app's own loop. Its model only knows about your project what your server says."""
    messages, searches, cents = [{"role": "user", "content": question}], 0, 0
    for _ in range(MOST):
        about = {"system": app.instructions} if app.instructions else {}
        reply = await asyncio.to_thread(send, messages, tools=tools, **about)
        cost_in, cost_out = PRICES[reply.model]  # dollars for a million tokens
        used = reply.usage
        cents += (used.input_tokens * cost_in + used.output_tokens * cost_out) / 10_000
        calls = [block for block in reply.content if block.type == "tool_use"]
        if not calls:
            break
        results = []
        for call in calls:
            if show:
                print(f"{call.name}: {', '.join(map(str, call.input.values()))}")
            got = await app.call_tool(call.name, call.input)
            content = [{"type": "text", "text": part.text} for part in got.content]
            result = {"type": "tool_result", "tool_use_id": call.id, "content": content}
            results.append(result | {"is_error": bool(got.is_error)})
        searches += len(calls)
        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": results})
    said = "".join(block.text for block in reply.content if block.type == "text")
    return {"said": said, "searches": searches, "cents": cents}


def names(said: str, right: set[str]) -> bool:
    """Is the address of a right page in the answer?"""
    links = re.findall(r"https?://[^\s)\]>\"'`*]+", said)
    named = {link.split("#")[0].rstrip("/.,") for link in links}
    return bool(named & {page.rstrip("/") for page in right})


def settings(options: list[str]) -> str:
    """What a real app needs: the full path to uv, and to this project."""
    start = ["--directory", str(Path.cwd()), "run", "python", *options]
    server = {"command": shutil.which("uv") or "uv", "args": start}
    return json.dumps({"mcpServers": {"sourcebook": server}}, indent=2)


def can_start() -> None:
    """If your server stops while Python reads it, this says why, in one line."""
    test = [sys.executable, "-c", "import sourcebook.server"]
    run = subprocess.run(test, capture_output=True, text=True)
    if run.returncode != 0:
        sys.exit(f"Your server can't start. {run.stderr.strip().splitlines()[-1]}")


async def main() -> None:
    options = {word for word in sys.argv[1:] if word in ("--team", "--settings")}
    question = " ".join(word for word in sys.argv[1:] if word not in options)
    start = ["-m", "sourcebook.server", *(["--team"] if "--team" in options else [])]
    if "--settings" in options:
        return print(settings(start))
    can_start()
    async with Client(StdioServerParameters(command=sys.executable, args=start)) as app:
        cards = (await app.list_tools()).tools
        tools = [
            {"name": card.name, "description": card.description, "input_schema": card.input_schema}
            for card in cards
        ]
        if question:
            return print((await ask(app, tools, question, show=True))["said"])
        asked = questions()
        answers = await asyncio.gather(*(ask(app, tools, question) for question, _ in asked))
    row = {"about": tools[0]["description"], "of": len(asked), "searched": 0, "named": 0}
    for (question, right), answer in zip(asked, answers, strict=True):
        named = names(answer["said"], right)
        row["named"] += named
        row["searched"] += answer["searches"] > 0
        times = "1 search" if answer["searches"] == 1 else f"{answer['searches']} searches"
        print(f"{'ok' if named else '<-':4}{question}  ({times})")
    row["cents"] = round(sum(answer["cents"] for answer in answers), 2)
    rows = (json.loads(RESULTS.read_text()) if RESULTS.exists() else []) + [row]
    RESULTS.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    print(f"\n{'what your server says':42}{'searched':>10}{'names a page':>14}{'cents':>7}")
    for row in rows:
        about = " ".join(row["about"].split())
        about = about if len(about) < 42 else about[:38] + "..."
        both = f"{row['searched']:4} of {row['of']}{row['named']:8} of {row['of']}"
        print(f"{about:42}{both}{row['cents']:7.2f}")


if __name__ == "__main__":
    asyncio.run(main())
