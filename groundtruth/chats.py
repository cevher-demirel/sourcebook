"""What does your agent still know after a long chat? Five long chats go through your memory, and
then come six questions about each of them.

uv run python -m groundtruth.chats (about three minutes)

Every count gets a row of its own, so you can see what a change in prompts/summary.md has brought.
"""

import csv
import json
from datetime import date
from pathlib import Path

from sourcebook.__main__ import agent_answer
from sourcebook.agent.memory import KEEP, MOST, Memory
from warmups.compare import PRICES

CHATS, SCHEDULE = Path("groundtruth/long_chats.json"), Path("data/team/schedule.csv")
CALLS, RESULTS = Path("logs/calls.jsonl"), Path("groundtruth/chats.json")
PROMPT = Path("prompts/summary.md")


def on_call_today(team: str) -> str:
    today = "fri to sun" if date.today().weekday() > 3 else "mon to thu"
    with SCHEDULE.open() as file:
        return next(r[today].split(",")[0] for r in csv.DictReader(file) if r["team"] == team)


def calls() -> list[dict]:
    return [json.loads(line) for line in CALLS.read_text().splitlines()] if CALLS.exists() else []


def cents(some: list[dict]) -> float:
    cost = 0
    for call in some:
        cost_in, cost_out = PRICES[call["model"]]  # dollars for a million tokens
        cost += (call["input_tokens"] * cost_in + call["output_tokens"] * cost_out) / 10_000
    return cost


def after(chat: dict) -> Memory:
    """Your memory, when it has been through this chat."""
    memory = Memory()
    for question, answer in chat["said"]:
        memory.remember(question, answer)
        memory.texts()  # as in a real chat: this goes out with the next question
    return memory


def main() -> None:
    chats, before, known, summaries = json.loads(CHATS.read_text()), len(calls()), {}, []
    for number, chat in enumerate(chats, start=1):
        print(f"\nChat {number}")
        memory = after(chat)
        summaries.append(memory.summary)
        for question, word in chat["asks"]:
            word = word or on_call_today(chat["team"])
            said, _ = agent_answer(question, team=True, memory=memory)
            ok = word.lower() in said.lower()
            known.setdefault(question, []).append(ok)
            print(f"{'ok' if ok else '<-':4}{question}  ({word})")
    none = f"(There's none. MOST is {MOST}, and this chat was never longer.)"
    print(f"\nYour summary of the last chat:\n\n{summaries[-1] or none}\n")
    for question, oks in known.items():
        print(f"{question:48}{sum(oks)} of {len(oks)}")
    words = sum(len(text.split()) for text in summaries) // len(summaries)
    row = {"prompt": PROMPT.read_text().strip(), "of": sum(map(len, known.values()))}
    row |= {"right": sum(map(sum, known.values())), "words": words}
    row |= {"cents": round(cents(calls()[before:]), 2), "most": MOST, "keep": KEEP}
    rows = (json.loads(RESULTS.read_text()) if RESULTS.exists() else []) + [row]
    RESULTS.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    print(f"\n{'prompts/summary.md':42}{'right':>9}{'words':>7}{'cents':>7}")
    for number, row in enumerate(rows):
        about = " ".join(row["prompt"].split())
        about = about if len(about) < 42 else about[:38] + "..."
        if number and row["prompt"] == rows[number - 1]["prompt"]:
            about = "(the same words again)"
        print(f"{about:42}{row['right']:3} of {row['of']}{row['words']:7}{row['cents']:7.2f}")


if __name__ == "__main__":
    main()
