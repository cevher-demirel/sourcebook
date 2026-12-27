"""Answer a question from the docs, with a numbered source after every cited part.

uv run python -m sourcebook "How long does Kubernetes wait before it force-kills a pod?"
"""
import sys
from pathlib import Path

import yaml

from llm.client import ask_with_sources
from sourcebook.ingest import collection
from sourcebook.retrieve import hybrid

PROMPT = yaml.safe_load(Path("prompts/answer.yaml").read_text(encoding="utf-8"))
DOCS_SITE = "https://kubernetes.io/docs/"
DEPTH = 10
NOTHING = "I can't find that in the docs."


def find(question: str, n: int = 5) -> list[dict]:
    """The top n fused chunks, best first, each with its text and facts."""
    ids = [chunk_id for chunk_id, _ in hybrid(question, n=n, depth=DEPTH)]
    records = collection().get(ids=ids, include=["documents", "metadatas"])
    rows = zip(records["ids"], records["documents"], records["metadatas"], strict=True)
    found = {chunk_id: {"id": chunk_id, "text": text, **facts} for chunk_id, text, facts in rows}
    return [found[chunk_id] for chunk_id in ids]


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


def answer(question: str) -> tuple[str, list[dict]]:
    found = find(question)
    documents = [(chunk["doc_id"], chunk["text"]) for chunk in found]
    parts = ask_with_sources(
        question,
        documents,
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT["model"],
        system=PROMPT["system"],
    )
    return footnotes(parts, [chunk["doc_id"] for chunk in found])


def main() -> None:
    question = " ".join(sys.argv[1:])
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook "How long does Kubernetes wait before it force-kills a pod?"')
    said, sources = answer(question)
    print(said)
    for number, source in enumerate(sources, start=1):
        print(f"\n[{number}] {address(source['page'])}")
        print(f'    "{source["quote"]}"')


if __name__ == "__main__":
    main()
