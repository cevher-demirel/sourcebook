"""Think step by step vs effort, on one question with a known answer."""
import json
import statistics
from pathlib import Path

from llm.client import ask

QUESTION = (
    "A model has a 2,000-token context window. The system prompt takes 312 tokens, "
    "each of the 3 earlier turns took 287 tokens, and you reserve 296 tokens for the "
    "reply. How many tokens are left for the new user message?"
)
ANSWER = "531"
WORDINGS = {
    "plain": QUESTION + " Reply with the number only.",
    "step by step": QUESTION + " Think step by step.",
}
RUNS = 5
LOG = Path("logs/calls.jsonl")


def last_row() -> dict:
    return json.loads(LOG.read_text(encoding="utf-8").splitlines()[-1])


for wording, prompt in WORDINGS.items():
    for effort in ("low", "high"):
        right = bare = 0
        outs, thinks = [], []
        for _ in range(RUNS):
            reply = ask(prompt, max_tokens=2000, output_config={"effort": effort})
            row = last_row()
            right += ANSWER in reply
            bare += reply.strip() == ANSWER
            outs.append(row["output_tokens"])
            thinks.append(row.get("thinking_tokens") or 0)
        print(
            f"{wording:>13} | {effort:>4} | right {right}/{RUNS} | number only {bare}/{RUNS} "
            f"| median out {statistics.median(outs)} | median thinking {statistics.median(thinks)}"
        )
