"""The baseline: the one page that shares the most words with the question. No chunks, no index, no model.

uv run python -m groundtruth.first_search "How long does Kubernetes wait before it force-kills a pod?"
"""
import re
import sys
from functools import cache

from sourcebook.chunk import DOCS
from sourcebook.parse import parse

PAGES = DOCS / "concepts/workloads/pods"


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


@cache
def pages() -> list[dict]:
    found = []
    for file in sorted(PAGES.rglob("*.md")):
        title, text = parse(file)
        found.append({"page": file.relative_to(DOCS).with_suffix("").as_posix(), "words": words(f"{title} {text}")})
    return found


def search(question: str, k: int = 1) -> list[dict]:
    asked = words(question)
    return sorted(pages(), key=lambda page: -len(asked & page["words"]))[:k]


if __name__ == "__main__":
    asked = words(" ".join(sys.argv[1:]))
    for found in search(" ".join(sys.argv[1:]), 5):
        print(f"{len(asked & found['words'])} of {len(asked)}  {found['page']}")
