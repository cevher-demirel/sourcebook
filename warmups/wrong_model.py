"""A deliberate mistake: the question embedded by a different model than the chunks."""
import json
import sys

import numpy as np
from sentence_transformers import SentenceTransformer

from sourcebook.embed import CHUNKS, VECTORS

rows = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines()]
vectors = np.load(VECTORS)
other = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
scores = vectors @ other.encode([sys.argv[1]], normalize_embeddings=True, convert_to_numpy=True)[0]
for i in np.argsort(-scores)[:3]:
    print(f"{scores[i]:.3f}  {rows[i]['id']}  {rows[i]['section']}")
