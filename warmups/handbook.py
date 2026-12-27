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
SYSTEM = "You help new colleagues with their first weeks. Be friendly."
SURE = 0.8
client = anthropic.Anthropic(timeout=60)


def embed(texts: list[str]) -> list:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    return [row.tolist() for row in model.encode(texts, normalize_embeddings=True)]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def cut(page: str, text: str) -> list[dict]:
    return [{"page": page, "text": text[start : start + 200]} for start in range(0, len(text), 200)]


def pieces() -> list[dict]:
    if INDEX.exists():
        return json.loads(INDEX.read_text(encoding="utf-8"))
    pages = {page.stem: page.read_text(encoding="utf-8") for page in sorted(PAGES.glob("*.md"))}
    found = [piece for page, text in pages.items() for piece in cut(page, text)]
    rows = embed([piece["text"] for piece in found])
    found = [piece | {"row": row} for piece, row in zip(found, rows, strict=True)]
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(found), encoding="utf-8")
    return found


def search(question: str, k: int = 3) -> list[dict]:
    found = pieces()
    by_words = BM25Okapi([words(piece["text"]) for piece in found]).get_scores(words(question))
    by_meaning = np.array([piece["row"] for piece in found]) @ embed([question])[0]
    by_meaning = np.where(by_meaning >= SURE, by_meaning, 0)
    points = by_words + by_meaning
    return [found[n] for n in np.argsort(-points, kind="stable")[:k]]


def answer(question: str) -> str:
    found = search(question)
    documents = [
        {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": piece["text"]},
            "title": piece["page"],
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
    return f"{said}\n\nFrom the page: {found[0]['page']}"


def check() -> None:
    lines = [line.split(" | ") for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    right = sum(page in [one["page"] for one in search(question, 30)] for page, question in lines)
    print(f"The right page: {right} of {len(lines)}")


if __name__ == "__main__":
    asked = " ".join(sys.argv[1:])
    check() if asked == "check" else print(answer(asked))
