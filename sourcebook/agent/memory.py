"""The memory of a chat. Claude keeps nothing between two questions, so my code sends what we've said."""
import re
from pathlib import Path

from llm.client import NoText, ask

PROMPT = Path("prompts/summary.md")
MOST, KEEP = 8, 4
SUMMARY_TOKENS = 2000


class Memory:
    def __init__(self) -> None:
        self.summary = ""
        self.said: list[str] = []

    def texts(self) -> list[str]:
        return [line for line in self.summary.splitlines() if line.strip()] + self.said

    def remember(self, question: str, answer: str) -> None:
        answer = re.sub(r" ?\[\d+]", "", answer)
        self.said += [f"Person: {question}", f"Sourcebook: {answer}"]
        if len(self.said) > MOST:
            self.shorten()

    def shorten(self) -> None:
        old = "\n\n".join([self.summary, *self.said[:-KEEP]]).strip()
        prompt = PROMPT.read_text(encoding="utf-8")
        try:
            self.summary = ask(f"<chat>\n{old}\n</chat>\n\n{prompt}", max_tokens=SUMMARY_TOKENS)
        except NoText:
            return
        self.said = self.said[-KEEP:]
