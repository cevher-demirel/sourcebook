"""Run every trial email through the extractor prompt and score the replies."""
import json
from pathlib import Path

import yaml

from llm.client import NoText, ask
from warmups.contact import settings

PROMPT = yaml.safe_load(Path("prompts/extractor.yaml").read_text(encoding="utf-8"))
TRIALS = yaml.safe_load(Path("warmups/trials.yaml").read_text(encoding="utf-8"))
RUNS = 5
LOG = Path("logs/calls.jsonl")


def extract(email: str) -> str:
    return ask(
        f"<email>\n{email}\n</email>",
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT["model"],
        **settings(),
    )


def parse(reply: str) -> dict | None:
    """The record only if the whole reply is one JSON object. A fence or a stray sentence: None."""
    try:
        obj = json.loads(reply)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def score(trial: dict) -> tuple[int, int]:
    parses = matches = 0
    for _ in range(RUNS):
        try:
            record = parse(extract(trial["email"]))
        except NoText as e:
            print(f"  no usable answer: {e.reason}")
            record = None
        if record is not None:
            parses += 1
            matches += record == trial["expected"]
    return parses, matches


start = len(LOG.read_text(encoding="utf-8").splitlines()) if LOG.exists() else 0
print(f"prompt v{PROMPT['version']}, effort {PROMPT['effort']}")
for trial in TRIALS:
    p, m = score(trial)
    print(f"{trial['id']:>10}: parses {p}/{RUNS}, matches {m}/{RUNS}")

rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines()[start:]]
rows = [r for r in rows if r.get("ok", True)]
out = sum(r["output_tokens"] for r in rows)
thinking = sum(r.get("thinking_tokens") or 0 for r in rows)
secs = sum(r["latency_s"] for r in rows)
print(f"{len(rows)} calls: {out} output tokens, {thinking} of them thinking, {secs:.1f} s")
