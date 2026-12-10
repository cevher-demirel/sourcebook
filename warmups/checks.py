"""Pass/fail checks for a glossary entry.

topic:          mentions "model", which separates this field from physics or psychology
two_sentences:  exactly two sentence endings
labels:         exactly two lines, starting "What it is:" and "Why it matters:"
"""
import re

LABELS = ("What it is:", "Why it matters:")


def topic(reply: str) -> bool:
    return "model" in reply.lower()


def two_sentences(reply: str) -> bool:
    return len(re.findall(r"[.!?](?=\s|$)", reply.strip())) == 2


def labels(reply: str) -> bool:
    lines = reply.strip().split("\n")
    return len(lines) == 2 and all(ln.startswith(lb) for ln, lb in zip(lines, LABELS, strict=True))


CHECKS = {"topic": topic, "two_sentences": two_sentences, "labels": labels}
