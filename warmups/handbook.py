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
SYSTEM = """You help new colleagues with their first weeks. Be friendly.
Answer only from the documents. If the answer isn't there, say so, and add nothing from memory."""
NOTHING = "I can't find that in the handbook. Ask the people team."
SHOWN = 3
client = anthropic.Anthropic(timeout=60)


def embed(texts: list[str]) -> list:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    return [row.tolist() for row in model.encode(texts, normalize_embeddings=True)]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def cut(page: str, text: str) -> list[dict]:
    title, *parts = re.split(r"^## ", text, flags=re.MULTILINE)
    title = title.strip("# \n")
    whole = [f"{title} > {part.strip()}" for part in parts] or [title]
    return [{"page": page, "text": piece} for piece in whole]


def pieces() -> list[dict]:
    before = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else []
    known = {piece["text"]: piece["row"] for piece in before}
    pages = {page.stem: page.read_text(encoding="utf-8") for page in sorted(PAGES.glob("*.md"))}
    found = [piece for page, text in pages.items() for piece in cut(page, text)]
    new = [piece["text"] for piece in found if piece["text"] not in known]
    known |= dict(zip(new, embed(new), strict=True)) if new else {}
    found = [piece | {"row": known[piece["text"]]} for piece in found]
    if found != before:
        INDEX.parent.mkdir(parents=True, exist_ok=True)
        INDEX.write_text(json.dumps(found), encoding="utf-8")
    return found


def search(question: str, k: int = SHOWN) -> list[dict]:
    found = pieces()
    by_words = BM25Okapi([words(piece["text"]) for piece in found]).get_scores(words(question))
    by_meaning = np.array([piece["row"] for piece in found]) @ embed([question])[0]
    points = np.zeros(len(found))
    for scores in (by_words, by_meaning):
        for place, n in enumerate(np.argsort(-scores, kind="stable")[:5], start=1):
            points[n] += 1 / (60 + place) if scores[n] > 0 else 0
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
    said = "".join(block.text for block in reply.content if block.type == "text")
    cited = [c.document_index for b in reply.content if b.type == "text" for c in b.citations or []]
    pages = list(dict.fromkeys(found[n]["page"] for n in cited))
    return f"{said}\n\nFrom the page: {', '.join(pages)}" if pages else NOTHING


def check() -> None:
    lines = [line.split(" | ") for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    right = sum(page in [one["page"] for one in search(question, SHOWN)] for page, question in lines)
    print(f"The right page: {right} of {len(lines)}")


if __name__ == "__main__":
    asked = " ".join(sys.argv[1:])
    check() if asked == "check" else print(answer(asked))
