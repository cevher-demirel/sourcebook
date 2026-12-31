"""What does a right answer cost? One search, my workflow and my agent get the same questions.

uv run python -m groundtruth.worth         (all three ways: 180 answers)
uv run python -m groundtruth.worth --new   (my rule and 32 new questions, without any answers)
uv run python -m groundtruth.worth --mine  (the way that my rule picks: 60 answers)

The course's program, fitted to my function names. Three kinds of questions, ten of each, each asked twice.
"""
import json
import re
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path
from statistics import median

import llm.client
from groundtruth.cards import asked
from groundtruth.retrieval import QUESTIONS, read
from groundtruth.three_ways import is_right, read_oncall
from groundtruth.ways import pairs
from llm.client import NoText
from sourcebook.__main__ import agent_answer, answer
from sourcebook.choose import choose
from sourcebook.search import search
from sourcebook.workflow import in_steps
from warmups.compare import PRICES

RESULTS, RULE = Path("groundtruth/worth.json"), Path("sourcebook/choose.py")
NEW = Path("groundtruth/new_words.txt")
WAYS = {"search": answer, "workflow": partial(answer, ranked=in_steps), "agent": agent_answer}
EACH, TRIES, AT_ONCE = 10, 2, 4
this_thread = threading.local()


def kinds() -> dict[str, list[tuple]]:
    """For each kind of question: what a right answer needs, and the question."""
    rows = read(QUESTIONS.read_text(encoding="utf-8-sig"))
    single = [([pages], question) for pages, question in rows]
    every = {"one question": single, "two in one": pairs(rows), "who is on call?": asked()}
    return {kind: questions[:EACH] for kind, questions in every.items()}


def counted(create: Callable) -> Callable:
    """The client's create(), but it also writes down what the call cost and how long somebody waited."""

    def call(request: dict):
        start = time.perf_counter()
        made = create(request)
        reply = made[0]
        cost_in, cost_out = PRICES[reply.model]
        cents = (reply.usage.input_tokens * cost_in + reply.usage.output_tokens * cost_out) / 10_000
        this_thread.calls.append((cents, time.perf_counter() - start))
        return made

    return call


def one_answer(job: tuple) -> dict:
    kind, needs, question, pick = job
    this_thread.calls = []
    way = pick(question, True)
    try:
        said, sources = WAYS[way](question, team=True)
    except NoText:
        said, sources = "", []
    cents, seconds = (sum(numbers) for numbers in zip(*this_thread.calls, strict=True))
    return {
        "kind": kind,
        "question": question,
        "way": way,
        "right": is_right(needs, said, sources),
        "cents": round(cents, 4),
        "seconds": round(seconds, 2),
    }


def side_by_side(work: Callable, jobs: list) -> list:
    got = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for one in pool.map(work, jobs):
            got.append(one)
            print(f"{len(got)} of {len(jobs)}", file=sys.stderr)
    return got


def count(pick: Callable) -> list[dict]:
    jobs = [(kind, *one, pick) for kind, questions in kinds().items() for one in questions]
    return side_by_side(one_answer, jobs * TRIES)


def rule() -> str:
    """A short name for this version of my rule, with its prompt if that's in a file."""
    text = RULE.read_text(encoding="utf-8")
    prompts = [Path(name) for name in sorted(set(re.findall(r"prompts/[\w-]+\.md", text)))]
    words = [text, *(prompt.read_text(encoding="utf-8") for prompt in prompts)]
    return sha256("".join(words).encode()).hexdigest()[:12]


def new_words(pick: Callable) -> dict:
    """Which way do questions take that my rule has never seen?"""

    def way_of(row: tuple[str, str]) -> str:
        this_thread.calls = []
        return pick(row[1], True)

    rows = read_oncall(NEW.read_text(encoding="utf-8-sig"))
    found = {"rule": rule(), "agent": 0, "workflow": 0, "of": len(rows) // 2}
    for (needs, question), way in zip(rows, side_by_side(way_of, rows), strict=True):
        if needs == "agent" and way != "agent":
            print(f"no person   {question}")
        elif needs != "agent" and way == "agent":
            print(f"too much    {question}")
        else:
            found[needs] += 1
    print(f"\n{found['agent']} of {found['of']} people get somebody on the phone.")
    print(f"{found['workflow']} of {found['of']} other questions don't pay for the agent.")
    return found


def row(name: str, answers: list[dict]) -> str:
    """How often it's right, what 100 right answers cost, and how long people wait."""
    right, cents = sum(one["right"] for one in answers), sum(one["cents"] for one in answers)
    waits = sorted(one["seconds"] for one in answers)
    price = f"{100 * cents / right:.1f} cents" if right else "-"
    slow = waits[int(0.9 * len(waits))]
    return f"  {name:12}{right:3} of {len(answers)}{price:>15}{median(waits):12.1f}{slow:12.1f}"


def save(results: dict) -> None:
    RESULTS.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    saved = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    llm.client.create = counted(llm.client.create)
    if "--new" in sys.argv:
        saved["new"] = new_words(choose)
        return save(saved)
    search("The first search starts the index.", team=True)
    if "--mine" in sys.argv:
        saved["yours"], saved["rule"] = count(choose), rule()
        for one in saved["yours"]:
            print(f"{'ok' if one['right'] else '<-':4}{one['way']:10}{one['question']}")
    else:
        for name in WAYS:
            print(name)
            saved[name] = count(lambda question, team, name=name: name)
    save(saved)
    print(f"\n{'':14}{'right':>8}{'100 right ones':>17}{'seconds':>10}{'slowest':>12}")
    for kind in kinds():
        print(kind)
        for name in [name for name in (*WAYS, "yours") if name in saved]:
            print(row(name, [one for one in saved[name] if one["kind"] == kind]))


if __name__ == "__main__":
    main()
