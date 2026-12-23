"""Print one record from the store, as the store holds it: the first one, or the ID you name."""
import sys

from sourcebook.ingest import collection

ids = sys.argv[1:2] or None
record = collection().get(ids=ids, limit=1, include=["embeddings", "metadatas", "documents"])
if not record["ids"]:
    sys.exit(f"not in the store: {ids[0]}")
print("id:       ", record["ids"][0])
print("embedding:", len(record["embeddings"][0]), "numbers, starting", record["embeddings"][0][:4])
print("metadata: ", record["metadatas"][0])
print("document: ", record["documents"][0])
