"""Does your agent use its second tool right? It gets the fifteen questions about who is on call.

uv run python -m groundtruth.cards (about two minutes)

Every version of your card gets a row of its own, so you can see what a change has brought.
"""

import csv
import json
import sys
from datetime import date
from pathlib import Path

import anthropic

from sourcebook.__main__ import agent_answer
from sourcebook.agent.tools import card_of, tools_for
from sourcebook.search import search
from warmups.compare import PRICES

OLD = """Your index still has yesterday's pages about who is on call. Take them away first:
  rm -rf data/team/on-call
  uv run python -m sourcebook.ingest"""
ONCALL, SCHEDULE = Path("groundtruth/oncall.txt"), Path("data/team/schedule.csv")
CALLS, TOOLS = Path("logs/calls.jsonl"), Path("logs/tools.jsonl")
RESULTS = Path("groundtruth/cards.json")


def lines(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []


def on_duty() -> dict[str, str]:
    """For each person who has the first half of the week: who of this team is on call today?"""
    today = "fri to sun" if date.today().weekday() > 3 else "mon to thu"
    with SCHEDULE.open() as file:
        rows = list(csv.DictReader(file))
    return {row["mon to thu"].split(",")[0]: row[today].split(",")[0] for row in rows}


def asked() -> list[tuple[str, str]]:
    """The name that has to be in the answer today, and the question."""
    rows = [line.split("|", 1) for line in ONCALL.read_text().splitlines() if "|" in line]
    people = on_duty()
    return [(people[name.strip()], question.strip()) for name, question in rows]


def cents(calls: list[dict]) -> float:
    cost = 0
    for call in calls:
        cost_in, cost_out = PRICES[call["model"]]  # dollars for a million tokens
        cost += (call["input_tokens"] * cost_in + call["output_tokens"] * cost_out) / 10_000
    return round(cost, 2)


def main() -> None:
    if any(one["page"].startswith("team/on-call/") for one in search("team on call", team=True)):
        sys.exit(OLD)  # or the agent reads an old name there, and never needs the tool
    card = card_of(tools_for(True)[1])
    calls, tools, right, questions = len(lines(CALLS)), len(lines(TOOLS)), 0, asked()
    for person, question in questions:
        before = len(lines(TOOLS))
        try:
            said, sources = agent_answer(question, team=True)
        except anthropic.AnthropicError:  # no key, no money, no internet: stop at once
            raise
        used = [line for line in lines(TOOLS)[before:] if line["tool"] == card["name"]]
        right += person in said
        words = "  ".join("!" * bool(u["error"]) + ", ".join(u["input"].values()) for u in used)
        note = "" if sources else "  (the answer had no source, so I don't see it)"  # Day 20
        print(
            f"{'ok' if person in said else '<-':4}{question}\n    {card['name']}: {words or '-'}{note}"
        )
    calls, tools = lines(CALLS)[calls:], lines(TOOLS)[tools:]
    errors = sum(bool(line["error"]) for line in tools if line["tool"] == card["name"])
    row = {"card": card, "of": len(questions), "right": right, "errors": errors}
    row |= {"steps": len(calls), "cents": cents(calls)}
    rows = (json.loads(RESULTS.read_text()) if RESULTS.exists() else []) + [row]
    RESULTS.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    print(f"\n{'':36}{'right':>9}{'errors':>8}{'steps':>7}{'cents':>7}")
    seen = []
    for row in rows:
        arguments = ", ".join(row["card"]["input_schema"]["properties"])
        about = f"{row['card']['name']}({arguments}): {row['card']['description']}".split("\n")[0]
        about = about if len(about) < 36 else about[:32] + "..."
        seen.append(about)
        if seen.count(about) > 1:  # another version of the same card
            about = f"{about[:29]}... ({seen.count(about)})"
        numbers = f"{row['errors']:8}{row['steps']:7}{row['cents']:7.2f}"
        print(f"{about:36}{row['right']:3} of {row['of']}{numbers}")


if __name__ == "__main__":
    main()
