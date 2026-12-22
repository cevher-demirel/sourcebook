"""Turn one docs page into clean text that keeps its headings and the facts its tags state."""
import re
from pathlib import Path

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
TITLE = re.compile(r"^title:\s*(.+)$", re.MULTILINE)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
TAG = re.compile(r"\{\{[<%](.*?)[>%]\}\}", re.DOTALL)
ANCHOR = re.compile(r"\s*\{#[^}]*\}")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')
QUOTED = re.compile(r'"([^"]*)"')
WHATS_NEXT = re.compile(r"^#+\s+whatsnext\b.*", re.DOTALL | re.MULTILINE)


def tag_text(match: re.Match) -> str:
    inner = match.group(1).strip()
    name = inner.split(maxsplit=1)[0] if inner else ""
    attributes = dict(ATTRIBUTE.findall(inner))
    if name == "feature-state":
        return "feature state: " + ", ".join(attributes.values())
    if name == "glossary_tooltip":
        return attributes.get("text") or attributes.get("term_id", "")
    if name == "heading":
        quoted = QUOTED.findall(inner)
        return quoted[0] if quoted else ""
    return ""


def parse(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8")
    front = FRONT_MATTER.match(raw)
    title = ""
    if front:
        found = TITLE.search(front.group(1))
        title = found.group(1).strip().strip("\"'") if found else ""
        raw = raw[front.end():]
    text = COMMENT.sub("", raw)
    text = TAG.sub(tag_text, text)
    text = ANCHOR.sub("", text)
    text = LINK.sub(r"\1", text)
    text = WHATS_NEXT.sub("", text)
    return title, text.strip()


if __name__ == "__main__":
    import sys

    title, text = parse(Path(sys.argv[1]))
    print(title)
    print(text)
