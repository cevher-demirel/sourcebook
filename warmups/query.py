"""Search the store with our own question vector, and print five hits with their facts."""
import sys

from sourcebook.embed import embed_question
from sourcebook.ingest import FACTS, collection

hits = collection().query(
    query_embeddings=[embed_question(sys.argv[1])],
    n_results=5,
    include=["distances", "documents", "metadatas"],
)
for chunk_id, distance, text, facts in zip(
    hits["ids"][0], hits["distances"][0], hits["documents"][0], hits["metadatas"][0], strict=True
):
    print(f"{distance:.3f}  {chunk_id}  {text[:70]!r}")
    for fact in FACTS:
        print(f"       {fact}: {(facts or {}).get(fact)}")
