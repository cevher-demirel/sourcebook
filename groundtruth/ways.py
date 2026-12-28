"""Which way to an answer is worth its price? Two questions of my list become one with two parts.

uv run python -m groundtruth.ways            (fifteen questions with two parts)
uv run python -m groundtruth.ways --single   (my thirty questions, one by one; saves nothing)
"""
import json
import sys
from decimal import Decimal
from pathlib import Path

from groundtruth.retrieval import QUESTIONS, coin, duel, read
from llm.client import NoText
from sourcebook.__main__ import answer
from sourcebook.workflow import in_steps

LOG = Path("logs/calls.jsonl")
RESULTS = Path("groundtruth/ways.json")
WAYS = {
    "one search": answer,
    "workflow": lambda question: answer(question, ranked=in_steps),
}


def pairs(questions: list[tuple[set[str], str]]) -> list[tuple[list[set[str]], str]]:
    two = zip(questions[::2], questions[1::2], strict=False)
    return [([right, also], f"{one} {other}") for (right, one), (also, other) in two]


def right(needs: list[set[str]], sources: list[dict]) -> bool:
    pages = {source["page"] for source in sources}
    return all(pages & need for need in needs)


def rows() -> list[dict]:
    if not LOG.exists():
        return []
    return [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls_made(new: list[dict]) -> int:
    return sum(1 for row in new if row.get("ok"))


def cents(new: list[dict]) -> Decimal:
    done = [row for row in new if row.get("ok")]
    unknown = sorted({row["model"] for row in done if row.get("cost_usd") is None})
    if unknown:
        sys.exit(f"No price for {', '.join(unknown)}: add it to PRICES_PER_MTOK in llm/client.py")
    return sum((Decimal(row["cost_usd"]) for row in done), Decimal(0)) * 100


def seconds(new: list[dict], of: int) -> float:
    return round(sum(row["latency_s"] for row in new) / of, 1)


def main() -> None:
    questions, single = read(QUESTIONS.read_text(encoding="utf-8-sig")), "--single" in sys.argv
    asked = [([pages], one) for pages, one in questions] if single else pairs(questions)
    results, made = {}, {name: [] for name in WAYS}
    print("  ".join(f"{name:10}" for name in WAYS))
    for needs, question in asked:
        results[question] = {}
        for name, way in WAYS.items():
            before = len(rows())
            try:
                _, sources = way(question)
            except NoText:
                sources = []
            made[name] += rows()[before:]
            results[question][name] = right(needs, sources)
        marks = ["ok" if good else "<-" for good in results[question].values()]
        print("  ".join(f"{mark:10}" for mark in marks), question)
    of, summary = len(asked), {"of": len(asked), "found": {}, "calls": {}, "cents": {}, "seconds": {}}
    print()
    for name in WAYS:
        found = sum(by[name] for by in results.values())
        price = round(float(cents(made[name])), 2)
        summary["found"][name], summary["calls"][name] = found, calls_made(made[name])
        summary["cents"][name], summary["seconds"][name] = price, seconds(made[name], of)
        print(
            f"{name}: {found} of {of}, {summary['calls'][name]} calls, {price:.2f} cents, "
            f"{summary['seconds'][name]} seconds for an answer"
        )
    won, lost = duel(results, "workflow", "one search")
    print(f"workflow against one search: {won} to {lost} (a coin: {coin(won, lost)})")
    if not single:
        RESULTS.write_text(json.dumps(summary | {"questions": results}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
