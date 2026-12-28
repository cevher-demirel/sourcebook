"""The tempting mistake: add each chunk's cosine similarity to its BM25 score, and sort."""
import sys

from sourcebook.embed import embed_question
from sourcebook.ingest import collection
from sourcebook.retrieve import keyword_index, tokenize

question = sys.argv[1]
records = collection().get(include=["embeddings"])
cosine = dict(zip(records["ids"], (records["embeddings"] @ embed_question(question)).tolist(), strict=True))
ids, _, index = keyword_index()
bm25 = dict(zip(ids, index.get_scores(tokenize(question)), strict=True))
total = sorted(ids, key=lambda chunk_id: cosine[chunk_id] + bm25[chunk_id], reverse=True)
print(f"cosine from {min(cosine.values()):.3f} to {max(cosine.values()):.3f}")
print(f"bm25   from {min(bm25.values()):.3f} to {max(bm25.values()):.3f}")
for chunk_id in total[:5]:
    print(f"{cosine[chunk_id] + bm25[chunk_id]:7.3f} = {cosine[chunk_id]:.3f} + {bm25[chunk_id]:6.3f}  {chunk_id}")
best_dense = max(cosine, key=cosine.get)
print(f"dense's first, {best_dense}, is number {total.index(best_dense) + 1} by the sum")
