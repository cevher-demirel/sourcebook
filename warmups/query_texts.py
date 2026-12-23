"""A deliberate mistake: pass the question as text, so Chroma embeds it with its own model."""
import sys

from sourcebook.ingest import collection

hits = collection().query(query_texts=[sys.argv[1]], n_results=5, include=["distances", "documents"])
for chunk_id, distance, text in zip(hits["ids"][0], hits["distances"][0], hits["documents"][0], strict=True):
    print(f"{distance:.3f}  {chunk_id}  {text[:70]!r}")
