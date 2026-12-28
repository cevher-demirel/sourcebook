"""Build the vector store from docs folders: one record per chunk, with its vector, text and five facts.

uv run python -m sourcebook.ingest data/docs
uv run python -m sourcebook.ingest data/team
"""
import sys
from pathlib import Path

import chromadb

from sourcebook.chunk import chunk_document
from sourcebook.embed import embed_chunks

STORE = Path("data/index/chroma")
COLLECTION = "chunks"
FINANCE = "reference/setup-tools/"
TEAM_ACL = "team"
FACTS = ("doc_id", "title", "section", "source", "acl")
BATCH = 200


def acl_for(doc_id: str) -> str:
    if doc_id.startswith("team/"):
        return TEAM_ACL
    return "finance" if doc_id.startswith(FINANCE) else "public"


def collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(STORE))
    return client.get_or_create_collection(COLLECTION)


def read(folders: list[str]) -> list[dict]:
    rows = []
    for folder in folders:
        for file in sorted(Path(folder).rglob("*.md")):
            for row in chunk_document(file):
                row["source"] = file.as_posix()
                row["acl"] = acl_for(row["doc_id"])
                rows.append(row)
    return rows


def batches(items: list, size: int = BATCH) -> list[slice]:
    return [slice(start, start + size) for start in range(0, len(items), size)]


def stale(stored: dict[str, str], read_now: set[str], folders: list[str]) -> list[str]:
    """Stored IDs from tonight's folders that weren't read this time. Other folders are never touched."""
    inside = tuple(Path(folder).as_posix().rstrip("/") + "/" for folder in folders)
    return sorted(
        chunk_id
        for chunk_id, source in stored.items()
        if source.startswith(inside) and chunk_id not in read_now
    )


def ingest(folders: list[str]) -> tuple[int, int, int]:
    rows = read(folders)
    store = collection()
    for part in batches(rows):
        batch = rows[part]
        stored = store.get(ids=[row["id"] for row in batch], include=["documents"])
        same = dict(zip(stored["ids"], stored["documents"], strict=True))
        batch = [row for row in batch if same.get(row["id"]) != row["text"]]
        if batch:
            texts = [row["text"] for row in batch]
            store.upsert(
                ids=[row["id"] for row in batch],
                embeddings=embed_chunks(texts),
                documents=texts,
                metadatas=[{fact: row[fact] for fact in FACTS} for row in batch],
            )
        print(f"{min(part.stop, len(rows))} of {len(rows)} chunks done, {len(batch)} embedded", flush=True)
    everything = store.get(include=["metadatas"])
    sources = dict(zip(everything["ids"], (facts["source"] for facts in everything["metadatas"]), strict=True))
    gone = stale(sources, {row["id"] for row in rows}, folders)
    for part in batches(gone):
        store.delete(ids=gone[part])
    return len(rows), len(gone), store.count()


if __name__ == "__main__":
    read_count, stale_count, stored = ingest(sys.argv[1:])
    print(f"{read_count} chunks read, {stale_count} stale deleted, {stored} stored")
