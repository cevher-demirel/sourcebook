"""Rank every chunk against one question by cosine similarity, and print the top three."""
import json
import sys

import numpy as np

from sourcebook.embed import CHUNKS, VECTORS, embed_question

rows = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines()]
vectors = np.load(VECTORS)
scores = vectors @ embed_question(sys.argv[1])
order = np.argsort(-scores)
for i in order[:3]:
    print(f"{scores[i]:.3f}  {rows[i]['id']}  {rows[i]['section']}")
if len(sys.argv) > 2:
    ids = [row["id"] for row in rows]
    rank = int(np.where(order == ids.index(sys.argv[2]))[0][0]) + 1
    print(f"rank of {sys.argv[2]}: {rank} of {len(rows)}")
