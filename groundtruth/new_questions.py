"""The model writes questions for my test set, one per page. None of them counts before I've read it.

uv run python -m groundtruth.new_questions
"""
import random
import sys
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from llm.client import chat
from sourcebook.chunk import DOCS
from sourcebook.parse import parse

FOLDERS = ("concepts/workloads/pods",)
NEW = Path("groundtruth/new.txt")
PROMPT = yaml.safe_load(Path("prompts/question.yaml").read_text(encoding="utf-8"))
HOW_MANY = 20
SHORT, LONG = 2_000, 10_000


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str
    question: str


def ask_question(title: str, text: str) -> Question:
    reply = chat(
        [{"role": "user", "content": f"# {title}\n\n{text[:LONG]}"}],
        max_tokens=PROMPT["max_tokens"],
        model=PROMPT["model"],
        system=PROMPT["system"],
        output_config={
            "effort": PROMPT["effort"],
            "format": {"type": "json_schema", "schema": Question.model_json_schema()},
        },
    )
    return Question.model_validate_json(reply)


def entry(page: str, new: Question) -> list[str]:
    question = " ".join(new.question.replace("|", "/").split())
    return [f"# {' '.join(new.answer.split())}", f"{page} | {question}", ""]


def main() -> None:
    if NEW.exists():
        sys.exit(f"{NEW} is still there. Move your good questions first, and then delete it.")
    files = [file for name in FOLDERS for file in sorted((DOCS / name).rglob("*.md"))]
    pages = {file.relative_to(DOCS).with_suffix("").as_posix(): parse(file) for file in files}
    long_enough = [page for page, (_, text) in pages.items() if len(text) >= SHORT]
    lines = []
    for page in random.sample(long_enough, min(HOW_MANY, len(long_enough))):
        new = ask_question(*pages[page])
        lines += entry(page, new)
        print(lines[-2])
    NEW.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n{len(lines) // 3} questions are in {NEW}. Read them, and move the good ones.")


if __name__ == "__main__":
    main()
