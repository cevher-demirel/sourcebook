"""Answer a question from the docs, with a numbered source after every cited part.

uv run python -m sourcebook "How long does Kubernetes wait before it force-kills a pod?"
uv run python -m sourcebook --team "Customers can't pay. Who do I call?"   (also the team's pages)
uv run python -m sourcebook --team --chat   (I can ask back)

choose.py picks the way to the answer. With --search, --workflow or --agent, I pick it myself.
"""
import sys
from pathlib import Path

import yaml

from llm.client import NoText, ask_with_sources
from sourcebook.agent.loop import CHAT, research
from sourcebook.agent.memory import Memory
from sourcebook.choose import WAYS, choose
from sourcebook.search import one_search, search
from sourcebook.workflow import in_steps

PROMPT = yaml.safe_load(Path("prompts/answer.yaml").read_text(encoding="utf-8"))
DOCS_SITE = "https://kubernetes.io/docs/"
NOTHING = "I can't find that in the docs."
NO_SOURCE = "(There's no source for this.)"
PICKED = {f"--{way}": way for way in WAYS}
OPTIONS = {"--team", "--chat", *PICKED}


def numbered(parts: list[tuple[str, list[tuple[str, str]]]]) -> tuple[str, list[dict]]:
    """Number the sources from 1 in order of first use; the same words from the same page keep their number."""
    said, sources = "", []
    for text, quotes in parts:
        numbers = set()
        for page, quote in quotes:
            source = {"page": page, "quote": " ".join(quote.split())}
            if source not in sources:
                sources.append(source)
            numbers.add(sources.index(source) + 1)
        said += text + "".join(f" [{number}]" for number in sorted(numbers))
    return (said, sources) if sources else (NOTHING, [])


def footnotes(parts: list[tuple[str, list[tuple[int, str]]]], pages: list[str]) -> tuple[str, list[dict]]:
    """The same, for citations that point at a document's number instead of its page."""
    return numbered([(text, [(pages[index], quote) for index, quote in quotes]) for text, quotes in parts])


def address(doc_id: str) -> str:
    if doc_id == CHAT:
        return doc_id
    if "/" not in doc_id:
        return f"{doc_id} (live, from the tool)"
    if doc_id.startswith("team/"):
        return doc_id
    return f"{DOCS_SITE}{doc_id.removesuffix('/_index')}/"


def answer(question: str, ranked=one_search, team: bool = False) -> tuple[str, list[dict]]:
    found = search(question, ranked, team=team)
    documents = [(chunk["page"], chunk["text"]) for chunk in found]
    parts = ask_with_sources(
        question,
        documents,
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT["model"],
        system=PROMPT["system"],
    )
    return footnotes(parts, [chunk["page"] for chunk in found])


def yes_or_no(tool: str, arguments: dict) -> bool:
    print(f"\nThe agent wants to use {tool}:")
    for name, value in arguments.items():
        print(f"  {name}: {value}")
    try:
        return input("Do it? [y/N] ").strip().lower() == "y"
    except EOFError:
        return False


def agent_answer(
    question: str, team: bool = False, show: bool = False, memory: Memory | None = None
) -> tuple[str, list[dict]]:
    before = memory.texts() if memory else []
    try:
        parts = research(question, team, show, yes_or_no if show else None, before=before)
    except NoText:
        return NOTHING, []
    said, sources = numbered(parts)
    if memory and not sources:
        said = "".join(text for text, _ in parts) + f"\n{NO_SOURCE}"
    return said, sources


def show_answer(said: str, sources: list[dict]) -> None:
    print(said)
    for number, source in enumerate(sources, start=1):
        print(f"\n[{number}] {address(source['page'])}")
        print(f'    "{source["quote"]}"')


def chat(team: bool) -> None:
    memory = Memory()
    print("Ask something. Just Enter ends our chat.")
    while question := input("\nYou: ").strip():
        said, sources = agent_answer(question, team, show=True, memory=memory)
        show_answer(said, sources)
        memory.remember(question, said)


def main() -> None:
    options = {word for word in sys.argv[1:] if word.startswith("--") and " " not in word}
    if unknown := options - OPTIONS:
        sys.exit(f"I don't know {', '.join(sorted(unknown))}. There's --team, --chat, {', '.join(PICKED)}.")
    picked = [way for option, way in PICKED.items() if option in options]
    if len(picked) > 1:
        sys.exit(f"Pick only one of {', '.join(PICKED)}.")
    question = " ".join(word for word in sys.argv[1:] if word not in options)
    team = "--team" in options
    if "--chat" in options:
        return chat(team)
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook "How long does Kubernetes wait before it force-kills a pod?"')
    way = picked[0] if picked else choose(question, team)
    print(f"way: {way}", file=sys.stderr)
    if way == "agent":
        said, sources = agent_answer(question, team, show=True)
    else:
        said, sources = answer(question, ranked=in_steps if way == "workflow" else one_search, team=team)
    show_answer(said, sources)


if __name__ == "__main__":
    main()
