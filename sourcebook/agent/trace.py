"""What has my agent done? Every step of a run leaves a line in logs/trace.jsonl.

uv run python -m sourcebook.agent.trace (the last run, step by step)
uv run python -m sourcebook.agent.trace 3 (the third last run)
uv run python -m sourcebook.agent.trace --all (one line for each run, and the most that one has used)

Your questions are in this file, and all the words that Claude has used. Git leaves logs/ alone.
"""

import json
import sys
from pathlib import Path

TRACE = Path("logs/trace.jsonl")
WHY = {
    None: "it never came to an end (you stopped it, or there was an error)",
    "end_turn": "Claude thought that it was finished",
    "steps": "its steps were used up",
    "cents": "its cents were used up",
    "seconds": "its seconds were used up",
    "max_tokens": "the answer was too long, and it was cut off",
    "refusal": "Claude didn't want to answer",
}


def write(run: str, question: str, calls: list, results: list, **numbers) -> None:
    """One line for one step. calls are Claude's tool_use blocks, results are what went back.

    numbers are cents and seconds for this step, and stopped: why it was the last one, or None.
    """
    tools = [
        {"tool": call.name, "input": call.input, "found": what_came_back(call.name, result)}
        for call, result in zip(calls, results, strict=True)
    ]
    line = {"run": run, "question": question, "tools": tools, **numbers}
    TRACE.parent.mkdir(exist_ok=True)
    with TRACE.open("a") as file:
        file.write(json.dumps(line, ensure_ascii=False) + "\n")


def what_came_back(tool: str, result: dict) -> str | list[str]:
    """The words of a result. A search brings too many of them, so there it's only its pages."""
    blocks = result["content"]
    if isinstance(blocks, str):
        return blocks
    pages = [block["source"] for block in blocks]
    return blocks[0]["content"][0]["text"] if pages == [tool] else pages


def runs() -> list[list[dict]]:
    """All runs, the oldest one first. Each run is a list of its steps."""
    found = {}
    for line in TRACE.read_text().splitlines() if TRACE.exists() else []:
        step = json.loads(line)
        found.setdefault(step["run"], []).append(step)
    return list(found.values())


def used(run: list[dict]) -> tuple[int, float, float]:
    """Steps, cents and seconds of a whole run."""
    return len(run), sum(step["cents"] for step in run), sum(step["seconds"] for step in run)


def in_columns(steps: int, cents: float, seconds: float) -> str:
    return f"{steps:3} steps {cents:7.2f} cents {seconds:6.1f} seconds"


def why(run: list[dict]) -> str:
    stopped = run[-1]["stopped"]
    return WHY.get(stopped, stopped)


def show_all() -> None:
    for run in runs():
        note = "" if run[-1]["stopped"] == "end_turn" else f"  <- {why(run)}"
        print(f"{in_columns(*used(run))}  {run[0]['question'][:50]}{note}")
    finished = [used(run) for run in runs() if run[-1]["stopped"] == "end_turn"]
    if finished:
        most = in_columns(*(max(numbers) for numbers in zip(*finished, strict=True)))
        print(f"\n{most}  the most that a finished run has used")


def show(run: list[dict]) -> None:
    print(run[0]["question"])
    for number, step in enumerate(run, start=1):
        print(f"\nstep {number}: {step['cents']:.2f} cents, {step['seconds']:.1f} seconds")
        for one in step["tools"]:
            found = one["found"]
            if isinstance(found, list):  # payments is enough of team/services/payments
                found = ", ".join(page.split("/")[-1] for page in found)
            print(f"  {one['tool']}: {', '.join(str(word) for word in one['input'].values())}")
            print(f"    -> {found}")
        if not step["tools"]:
            print("  the answer")
    steps, cents, seconds = used(run)
    print(f"\n{steps} steps, {cents:.2f} cents, {seconds:.1f} seconds")
    print(f"It stopped because {why(run)}.")


def main() -> None:
    word = sys.argv[1] if len(sys.argv) > 1 else "1"
    if not runs():
        sys.exit("There's no run yet. Ask your agent something first.")
    if word == "--all":
        return show_all()
    if not word.isdigit() or not 0 < int(word) <= len(runs()):
        sys.exit(f"There are {len(runs())} runs. 1 is the last one, and --all shows them all.")
    show(runs()[-int(word)])


if __name__ == "__main__":
    main()
