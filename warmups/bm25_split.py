"""Keyword search with the simplest splitter: spaces. Prints the question's words and the top five."""
import sys

from rank_bm25 import BM25Okapi

from sourcebook.ingest import collection

records = collection().get(include=["documents"])
index = BM25Okapi([text.split() for text in records["documents"]])
words = sys.argv[1].split()
scores = index.get_scores(words)
print(words)
ranked = sorted(zip(records["ids"], scores, strict=True), key=lambda pair: pair[1], reverse=True)
for chunk_id, score in ranked[:5]:
    print(f"{score:6.2f}  {chunk_id}")
