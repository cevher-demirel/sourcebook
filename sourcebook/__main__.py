"""Answer a question from the docs, with a numbered source after every cited part.

uv run python -m sourcebook "How long does Kubernetes wait before it force-kills a pod?"
"""
import sys
from pathlib import Path

import yaml

from llm.client import ask_with_sources
from sourcebook.search import one_search, search
from sourcebook.workflow import in_steps

PROMPT = yaml.safe_load(Path("prompts/answer.yaml").read_text(encoding="utf-8"))
DOCS_SITE = "https://kubernetes.io/docs/"
NOTHING = "I can't find that in the docs."


def footnotes(parts: list[tuple[str, list[tuple[int, str]]]], pages: list[str]) -> tuple[str, list[dict]]:
    """Number the sources from 1 in order of first use; the same words from the same page keep their number."""
    said, sources = "", []
    for text, quotes in parts:
        numbers = set()
        for index, quote in quotes:
            source = {"page": pages[index], "quote": " ".join(quote.split())}
            if source not in sources:
                sources.append(source)
            numbers.add(sources.index(source) + 1)
        said += text + "".join(f" [{number}]" for number in sorted(numbers))
    return (said, sources) if sources else (NOTHING, [])


def address(doc_id: str) -> str:
    return f"{DOCS_SITE}{doc_id.removesuffix('/_index')}/"


def answer(question: str, ranked=one_search) -> tuple[str, list[dict]]:
    found = search(question, ranked)
    documents = [(chunk["page"], chunk["text"]) for chunk in found]
    parts = ask_with_sources(
        question,
        documents,
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT["model"],
        system=PROMPT["system"],
    )
    return footnotes(parts, [chunk["page"] for chunk in found])


def main() -> None:
    question = " ".join(sys.argv[1:])
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook "How long does Kubernetes wait before it force-kills a pod?"')
    said, sources = answer(question, ranked=in_steps)
    print(said)
    for number, source in enumerate(sources, start=1):
        print(f"\n[{number}] {address(source['page'])}")
        print(f'    "{source["quote"]}"')


if __name__ == "__main__":
    main()
