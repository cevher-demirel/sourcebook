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
PIECE = 200  # letters
SURE = 0.8  # when two texts are less than 80% the same, it's not an answer
SYSTEM = """You help new colleagues with their first weeks.
Be friendly, and answer every question."""
client = anthropic.Anthropic(timeout=60)


def embed(texts: list[str]) -> list:
    from fastembed import TextEmbedding

    model = TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir="data/cache")
    return [row.tolist() for row in model.embed(texts)]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def pieces() -> list[dict]:
    """The whole handbook in small pieces, each one with its numbers."""
    if INDEX.exists():  # that saves a lot of time
        return json.loads(INDEX.read_text())
    found = []
    for page in sorted(PAGES.glob("*.md")):
        text = page.read_text()
        for n in range(0, len(text), PIECE):
            found.append({"page": page.stem, "text": text[n : n + PIECE]})
    for piece, row in zip(found, embed([piece["text"] for piece in found])):
        piece["row"] = row
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(found))
    return found


def search(question: str, k: int = 3) -> list[dict]:
    """The k best pieces, by words and by meaning."""
    found = pieces()
    by_words = BM25Okapi([words(piece["text"]) for piece in found]).get_scores(words(question))
    by_meaning = np.array([piece["row"] for piece in found]) @ embed([question])[0]
    by_meaning[by_meaning < SURE] = 0
    best = np.argsort(-(by_words + by_meaning), kind="stable")
    return [found[n] for n in best[:k]]


def answer(question: str) -> str:
    found = search(question)
    texts = "\n\n".join(piece["text"] for piece in found)
    reply = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=2000,
        system=SYSTEM,
        messages=[{"role": "user", "content": f"{texts}\n\n{question}"}],
    )
    said = "".join(block.text for block in reply.content if block.type == "text")
    return f"{said}\n\nFrom the page: {found[0]['page']}"


def check() -> None:
    lines = [line.split(" | ") for line in QUESTIONS.read_text().splitlines()]
    right = sum(page in [one["page"] for one in search(question, 30)] for page, question in lines)
    print(f"The right page: {right} of {len(lines)}")


if __name__ == "__main__":
    asked = " ".join(sys.argv[1:])
    check() if asked == "check" else print(answer(asked))
