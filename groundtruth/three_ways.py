"""One search, the workflow and the agent answer the same questions.

uv run python -m groundtruth.three_ways           (who is on call? groundtruth/oncall.txt, with --team)
uv run python -m groundtruth.three_ways --pairs   (two questions in one, from groundtruth/questions.txt)
"""
import json
import sys
from itertools import combinations
from pathlib import Path

from groundtruth.retrieval import QUESTIONS, coin, duel, read
from groundtruth.ways import calls_made, cents, pairs, right, rows, seconds
from llm.client import NoText
from sourcebook.__main__ import agent_answer, answer
from sourcebook.workflow import in_steps

ONCALL = Path("groundtruth/oncall.txt")
WAYS = {
    "one search": lambda question, team: answer(question, team=team),
    "workflow": lambda question, team: answer(question, ranked=in_steps, team=team),
    "agent": lambda question, team: agent_answer(question, team=team),
}


def read_oncall(text: str) -> list[tuple[str, str]]:
    lines = [line for line in text.splitlines() if "|" in line and not line.startswith("#")]
    return [(name.strip(), question.strip()) for name, question in (line.split("|", 1) for line in lines)]


def is_right(needs: str | list[set[str]], said: str, sources: list[dict]) -> bool:
    if isinstance(needs, str):
        return needs in said
    return right(needs, sources)


def main() -> None:
    two = "--pairs" in sys.argv
    if two:
        asked = pairs(read(QUESTIONS.read_text(encoding="utf-8-sig")))
    else:
        asked = read_oncall(ONCALL.read_text(encoding="utf-8-sig"))
    results, made = {}, {name: [] for name in WAYS}
    print("  ".join(f"{name:10}" for name in WAYS))
    for needs, question in asked:
        results[question] = {}
        for name, way in WAYS.items():
            before = len(rows())
            try:
                said, sources = way(question, not two)
            except NoText:
                said, sources = "", []
            made[name] += rows()[before:]
            results[question][name] = is_right(needs, said, sources)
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
    for other, name in combinations(WAYS, 2):
        won, lost = duel(results, name, other)
        print(f"{name} against {other}: {won} to {lost} (a coin: {coin(won, lost)})")
    saved = Path("groundtruth/pairs.json") if two else ONCALL.with_suffix(".json")
    saved.write_text(json.dumps(summary | {"questions": results}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
