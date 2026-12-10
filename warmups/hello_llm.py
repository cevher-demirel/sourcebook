"""Compare the old prompt with the new system prompt: same terms, five runs each."""
import sys

from llm.client import NoText, ask
from warmups.checks import CHECKS

QUESTION = "In two sentences, what is {term}?"
SYSTEM = """You write glossary entries for software engineers who are new to language models.

Rules:
- Exactly two sentences.
- Sentence one says what the term is.
- Sentence two says why it matters to an engineer.
- Plain words, no analogies.

Output format: two lines, each starting with its label.
What it is: <one sentence>
Why it matters: <one sentence>"""
RUNS = 5


def old(term: str) -> str:
    return ask(QUESTION.format(term=term), strict=False)


def new(term: str) -> str:
    return ask(term, system=SYSTEM, strict=False)


def run(prompt, term: str) -> dict:
    counts = {name: 0 for name in CHECKS}
    for i in range(1, RUNS + 1):
        try:
            reply = prompt(term)
        except NoText as e:
            reply = f"[no usable answer: {e.reason}]"
        print(f"\n--- {prompt.__name__} | {term} | run {i} ---\n{reply}")
        for name, check in CHECKS.items():
            counts[name] += check(reply)
    return counts


results = {term: (run(old, term), run(new, term)) for term in sys.argv[1:]}

print("\n=== old -> new ===")
for term, (o, n) in results.items():
    print(f"{term}: " + ", ".join(f"{c} {o[c]}->{n[c]}" for c in CHECKS))
