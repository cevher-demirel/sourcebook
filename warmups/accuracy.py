"""Score the extractor field by field against hand-written labels."""
import json
from pathlib import Path

from warmups.contact import PROMPT
from warmups.extract import NoRecord, extract

LABELS = Path("warmups/labels.jsonl")
FIELDS = ("name", "title", "company", "email", "phone")


def norm(value: str | None) -> str | None:
    if value is None:
        return None
    return " ".join(value.split()).casefold()


def misses(record: dict, label: dict) -> list[str]:
    return [field for field in FIELDS if norm(record.get(field)) != norm(label[field])]


def main() -> None:
    labels = [json.loads(line) for line in LABELS.read_text(encoding="utf-8").splitlines() if line.strip()]
    hits = dict.fromkeys(FIELDS, 0)
    for label in labels:
        email = Path(label["input"]).read_text(encoding="utf-8")
        try:
            record = extract(email).model_dump()
        except NoRecord as exc:
            print(f"{label['input']}: no record ({exc})")
            record = {}
        missed = misses(record, label)
        for field in FIELDS:
            if field in missed:
                print(f"MISS {label['input']} {field}: expected {label[field]!r}, got {record.get(field)!r}")
            else:
                hits[field] += 1
    print(f"\nprompt v{PROMPT['version']}, n={len(labels)}")
    for field in FIELDS:
        print(f"{field:8} {hits[field]}/{len(labels)}")


if __name__ == "__main__":
    main()
