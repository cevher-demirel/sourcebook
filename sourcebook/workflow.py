"""A workflow: Claude writes the searches, my code runs them, and Claude answers from what they find.

uv run python -m sourcebook.workflow "How long is the grace period, and what does an init container do?"
(the searches and the chunk IDs they find together, without an answer)
"""
import sys
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from llm.client import NoText, chat
from sourcebook.retrieve import hybrid, rrf

PROMPT = yaml.safe_load(Path("prompts/searches.yaml").read_text(encoding="utf-8"))
MOST = 3
ENOUGH = 8
EACH = 10


class Searches(BaseModel):
    model_config = ConfigDict(extra="forbid")

    searches: list[str]


def write_searches(question: str) -> list[str]:
    reply = chat(
        [{"role": "user", "content": question}],
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT.get("model"),
        system=PROMPT["system"],
        output_config={
            "effort": PROMPT["effort"],
            "format": {"type": "json_schema", "schema": Searches.model_json_schema()},
        },
    )
    return Searches.model_validate_json(reply).searches


def searches_for(question: str) -> list[str]:
    try:
        written = write_searches(question)
    except (NoText, ValidationError):
        written = []
    kept = [" ".join(one.split()) for one in written if one.strip()]
    return kept[:MOST] or [question]


def run(searches: list[str], n: int = ENOUGH, team: bool = False) -> list[str]:
    lists = [[chunk_id for chunk_id, _ in hybrid(one, n=EACH, depth=EACH, team=team)] for one in searches]
    return [chunk_id for chunk_id, _ in rrf(lists)][:n]


def in_steps(question: str, n: int = ENOUGH, team: bool = False) -> list[str]:
    return run(searches_for(question), n, team)


def main() -> None:
    question = " ".join(sys.argv[1:])
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook.workflow "How long is the grace period?"')
    searches = searches_for(question)
    print("Claude's searches:", *searches, sep="\n  ")
    print("\nWhat they find together:", *run(searches), sep="\n  ")


if __name__ == "__main__":
    main()
