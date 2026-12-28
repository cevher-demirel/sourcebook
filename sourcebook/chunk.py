"""Cut parsed pages into chunks on headings, then paragraphs, with the title and section on top."""
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

from sourcebook.parse import parse

DOCS = Path("data/docs")
TEAM = Path("data/team")
OUT = Path("data/index/chunks.jsonl")
MAX_WORDS = 180  # 220 let tables and command output pass the embedding model's 512 tokens
OVERLAP_WORDS = 30
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def sections(text: str) -> Iterator[tuple[list[str], str]]:
    path: list[tuple[int, str]] = []
    body: list[str] = []
    in_code = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        heading = None if in_code else HEADING.match(line)
        if heading is None:
            body.append(line)
            continue
        yield [name for _, name in path], "\n".join(body).strip()
        level = len(heading.group(1))
        path = [(lvl, name) for lvl, name in path if lvl < level] + [(level, heading.group(2).strip())]
        body = []
    yield [name for _, name in path], "\n".join(body).strip()


def pack(body: str) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    for paragraph in paragraphs:
        words = len(" ".join(current).split())
        if current and words + len(paragraph.split()) > MAX_WORDS:
            chunks.append("\n\n".join(current))
            current = [" ".join(chunks[-1].split()[-OVERLAP_WORDS:])]
        current.append(paragraph)
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def doc_id_of(path: Path) -> str:
    """A Kubernetes page keeps its path inside data/docs; a team page gets team/ in front."""
    for root, prefix in ((DOCS, ""), (TEAM, "team/")):
        if path.is_relative_to(root):
            return prefix + path.relative_to(root).with_suffix("").as_posix()
    raise ValueError(f"{path} is neither in {DOCS} nor in {TEAM}")


def chunk_document(path: Path) -> list[dict]:
    doc_id = doc_id_of(path)
    title, text = parse(path)
    rows = []
    for section_path, body in sections(text):
        if not body:
            continue
        for piece in pack(body):
            header = " > ".join([title, *section_path])
            rows.append(
                {
                    "id": f"{doc_id}#{len(rows)}",
                    "doc_id": doc_id,
                    "title": title,
                    "section": " > ".join(section_path),
                    "text": f"{header}\n\n{piece}",
                }
            )
    return rows


def main() -> None:
    files = []
    for arg in sys.argv[1:]:
        path = Path(arg)
        files.extend(sorted(path.rglob("*.md")) if path.is_dir() else [path])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with OUT.open("w", encoding="utf-8") as f:
        for file in files:
            for row in chunk_document(file):
                f.write(json.dumps(row) + "\n")
                count += 1
    print(f"{len(files)} pages, {count} chunks -> {OUT}")


if __name__ == "__main__":
    main()
