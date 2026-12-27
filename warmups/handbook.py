"""Answers the questions of new colleagues from our handbook.

uv run python -m warmups.handbook "How many days of vacation do I get?"
uv run python -m warmups.handbook check (how often is the right page found?)
"""

import json
import re
import sys
from pathlib import Path

import anthropic
import numpy as np
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi

load_dotenv()
PAGES, INDEX = Path("samples/handbook"), Path("data/index/handbook.json")
QUESTIONS = Path("samples/handbook_questions.txt")
SHOWN = 3
K = 60
SYSTEM = """You help new colleagues with their first weeks. Be friendly.
Answer only from the documents. If the answer isn't there, say so, and add nothing from memory."""
NOTHING = "I can't find that in the handbook. Ask the people team."
client = anthropic.Anthropic(timeout=60)


def embed(texts: list[str]) -> list:
    from fastembed import TextEmbedding

    model = TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir="data/cache")
    return [row.tolist() for row in model.embed(texts)]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def cut(page: str, text: str) -> list[dict]:
    """One piece per section, with the page's title in front."""
    title, *sections = re.split(r"^## ", text, flags=re.MULTILINE)
    title = title.strip("# \n")
    whole = [f"{title} > {section.strip()}" for section in sections] or [title]
    return [{"page": page, "text": piece} for piece in whole]


def pieces() -> list[dict]:
    """The whole handbook in pieces, read from the pages every time; unchanged pieces keep their numbers."""
    before = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else []
    known = {piece["text"]: piece["row"] for piece in before}
    found = [
        piece
        for page in sorted(PAGES.glob("*.md"))
        for piece in cut(page.stem, page.read_text(encoding="utf-8"))
    ]
    new = [piece["text"] for piece in found if piece["text"] not in known]
    if new:
        known |= dict(zip(new, embed(new), strict=True))
    found = [piece | {"row": known[piece["text"]]} for piece in found]
    if found != before:
        INDEX.parent.mkdir(parents=True, exist_ok=True)
        INDEX.write_text(json.dumps(found), encoding="utf-8")
    return found


def search(question: str, k: int = SHOWN) -> list[dict]:
    """The k best pieces: the places by words and by meaning, fused by reciprocal rank."""
    found = pieces()
    by_words = BM25Okapi([words(piece["text"]) for piece in found]).get_scores(words(question))
    by_meaning = np.array([piece["row"] for piece in found]) @ np.array(embed([question])[0])
    points = np.zeros(len(found))
    for scores in (by_words, by_meaning):
        for place, n in enumerate(np.argsort(-scores, kind="stable"), start=1):
            if scores[n] > 0:
                points[n] += 1 / (K + place)
    return [found[n] for n in np.argsort(-points, kind="stable")[:k]]


def answer(question: str) -> str:
    found = search(question)
    documents = [
        {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": piece["text"]},
            "title": piece["page"],
            "citations": {"enabled": True},
        }
        for piece in found
    ]
    reply = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=2000,
        system=SYSTEM,
        messages=[{"role": "user", "content": [*documents, {"type": "text", "text": question}]}],
    )
    text = [block for block in reply.content if block.type == "text"]
    cited = [cite.document_index for block in text for cite in block.citations or []]
    if reply.stop_reason != "end_turn" or not cited:
        return NOTHING
    pages = dict.fromkeys(found[n]["page"] for n in cited)
    said = "".join(block.text for block in text)
    return f"{said}\n\nFrom the page: {', '.join(pages)}"


def check() -> None:
    """How often a right page is among the pieces Claude gets."""
    text = QUESTIONS.read_text(encoding="utf-8")
    lines = [line.split(" | ") for line in text.splitlines() if line.strip()]
    right = sum(page in [one["page"] for one in search(question)] for page, question in lines)
    print(f"The right page: {right} of {len(lines)}")


if __name__ == "__main__":
    asked = " ".join(sys.argv[1:])
    check() if asked == "check" else print(answer(asked))
