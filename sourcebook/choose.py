"""Which way does a question take: one search, my workflow or my agent?

uv run python -m sourcebook.choose --team "Customers can't pay. Who do I call?"
(only the name of the way, without an answer)
"""
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from llm.client import NoText, ask_for

WAYS = ("search", "workflow", "agent")
PROMPT = Path("prompts/choose.md")


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid")

    way: Literal["workflow", "agent"]


def choose(question: str, team: bool = False) -> str:
    """Claude reads the question and only names the way. Without a clear answer, it's the agent."""
    if not team:
        return "workflow"
    try:
        return ask_for(Route, question, system=PROMPT.read_text(encoding="utf-8")).way
    except (NoText, ValidationError):
        return "agent"


def main() -> None:
    question = " ".join(word for word in sys.argv[1:] if word != "--team")
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook.choose --team "Who do I call?"')
    print(choose(question, team="--team" in sys.argv[1:]))


if __name__ == "__main__":
    main()
