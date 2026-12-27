"""How often does each search find a right page, and is one of them really better?

uv run python -m groundtruth.retrieval

The model isn't asked, so this costs nothing.
"""
import json
from math import comb
from pathlib import Path

from groundtruth.first_search import search as first_search
from sourcebook.retrieve import dense, hybrid, keyword

QUESTIONS, RESULTS = Path("groundtruth/questions.txt"), Path("groundtruth/retrieval.json")
SHOWN = 5
ANSWER_DEPTH = 10


def pages_of(ids: list[str]) -> list[dict]:
    return [{"page": chunk_id.split("#")[0]} for chunk_id in ids]


def words(question: str) -> list[dict]:
    return pages_of(keyword(question, SHOWN))


def meaning(question: str) -> list[dict]:
    return pages_of(dense(question, SHOWN))


def both(question: str) -> list[dict]:
    return pages_of([chunk_id for chunk_id, _ in hybrid(question, n=SHOWN, depth=ANSWER_DEPTH)])


def both50(question: str) -> list[dict]:
    return pages_of([chunk_id for chunk_id, _ in hybrid(question, n=SHOWN, depth=50)])


ALL = {"baseline": first_search, "words": words, "meaning": meaning, "both": both, "both50": both50}


def read(text: str) -> list[tuple[set[str], str]]:
    lines = [line for line in text.splitlines() if line.strip() and not line.startswith("#")]
    pairs = [line.split("|", 1) for line in lines]
    return [({page.strip() for page in pages.split(",")}, words.strip()) for pages, words in pairs]


def duel(results: dict[str, dict], one: str, other: str) -> tuple[int, int]:
    won = sum(by[one] and not by[other] for by in results.values())
    lost = sum(by[other] and not by[one] for by in results.values())
    return won, lost


def coin(won: int, lost: int) -> str:
    n, more = won + lost, max(won, lost)
    often = min(1, 2 * sum(comb(n, k) for k in range(more, n + 1)) / 2**n)
    return f"{100 * often:.0f} of 100" if often >= 0.01 else "less than 1 of 100"


def main() -> None:
    questions, results = read(QUESTIONS.read_text(encoding="utf-8-sig")), {}
    print("  ".join(f"{name:8}" for name in ALL))
    for right, question in questions:
        pages = {name: {one["page"] for one in find(question)} for name, find in ALL.items()}
        results[question] = {name: bool(right & found) for name, found in pages.items()}
        marks = ["ok" if good else "<-" for good in results[question].values()]
        print("  ".join(f"{mark:8}" for mark in marks), question)
    of, found = len(questions), {name: sum(by[name] for by in results.values()) for name in ALL}
    print("\nThe right page:", ", ".join(f"{name} {n} of {of}" for name, n in found.items()))
    for name in ALL:
        if name != "both":
            won, lost = duel(results, "both", name)
            print(f"both against {name}: {won} to {lost} (a coin: {coin(won, lost)})")
    RESULTS.write_text(json.dumps({"of": of, "found": found, "questions": results}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
