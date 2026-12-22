"""Print twenty chunks picked at random, the same twenty every run."""
import json
import random
from pathlib import Path

rows = [json.loads(line) for line in Path("data/index/chunks.jsonl").read_text(encoding="utf-8").splitlines()]
random.seed(16)
for i, row in enumerate(random.sample(rows, min(20, len(rows))), 1):
    print(f"\n===== {i}. {row['id']} ({len(row['text'].split())} words) =====")
    print(row["text"])
