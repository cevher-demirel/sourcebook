import hashlib
from types import SimpleNamespace

import numpy as np
import pytest

from warmups import handbook

PARKING = "# Getting to the office\n\n## Cars\n\nThere are twelve places behind the building for colleagues who drive.\n"
LAPTOP = "# Your laptop\n\n## Lost or stolen laptop\n\nCall the IT hotline at extension 4040 right away.\n"
PAY = "# Pay\n\n## Payday\n\nSalaries are paid on the 25th of each month.\n"
PAGES = {"parking": PARKING, "laptop": LAPTOP, "pay": PAY}
MANY = {
    f"page-{n}": f"# Page {n}\n\n## Part {n}\n\nNotes about topic {n}: meetings, coffee, plants and printers.\n"
    for n in range(12)
}


SAME_MEANING = {"automobile": "cars", "car": "cars", "vehicle": "cars", "leave": "park", "parking": "park"}


def fake_embed(texts: list[str]) -> list:
    """A pretend model: words with the same meaning get the same number, other words don't."""
    rows = []
    for text in texts:
        row = np.zeros(384)
        for word in (SAME_MEANING.get(word, word) for word in handbook.words(text)):
            row[int(hashlib.md5(word.encode()).hexdigest(), 16) % 384] += 1
        rows.append((row / (np.linalg.norm(row) or 1)).tolist())
    return rows


class FakeClaude:
    def __init__(self, says: str, quotes: str | None) -> None:
        self.says, self.quotes, self.request = says, quotes, None
        self.messages = self

    def create(self, **request):
        self.request = request
        blocks = request["messages"][0]["content"][:-1]
        cited = [
            SimpleNamespace(document_index=n, cited_text=self.quotes)
            for n, block in enumerate(blocks)
            if self.quotes and block.get("citations", {}).get("enabled") and self.quotes in block["source"]["data"]
        ][:1]
        text = SimpleNamespace(type="text", text=self.says, citations=cited or None)
        return SimpleNamespace(content=[text], stop_reason="end_turn")


@pytest.fixture
def desk(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "handbook"
    monkeypatch.setattr(handbook, "embed", fake_embed)
    monkeypatch.setattr(handbook, "PAGES", folder)
    monkeypatch.setattr(handbook, "INDEX", tmp_path / "data" / "index" / "handbook.json")
    monkeypatch.setattr(handbook, "QUESTIONS", tmp_path / "questions.txt")

    def run(question, pages, says="I don't know.", quotes=None, questions=None):
        folder.mkdir(exist_ok=True)
        for old in folder.glob("*.md"):
            old.unlink()
        for name, text in pages.items():
            (folder / f"{name}.md").write_text(text, encoding="utf-8")
        fake = FakeClaude(says, quotes)
        monkeypatch.setattr(handbook, "client", fake)
        if question == "check":
            handbook.QUESTIONS.write_text("\n".join(f"{p} | {q}" for p, q in questions), encoding="utf-8")
            handbook.check()
            return "", capsys.readouterr().out
        print(handbook.answer(question))
        request = fake.request
        got = "\n".join(
            [request["system"]]
            + [block.get("source", {}).get("data", block.get("text", "")) for block in request["messages"][0]["content"]]
        )
        return got, capsys.readouterr().out

    return run


def test_the_places_for_cars(desk):
    got, screen = desk("Where are the places for cars?", PAGES, says="Behind the building.", quotes="twelve places")
    assert "twelve places" in got
    assert "Behind the building." in screen


def test_the_check_counts(desk):
    _, screen = desk("check", PAGES, questions=[("parking", "Where are the places for cars?")])
    assert "The right page: 1 of 1" in screen


def test_day15_the_rule_says_only_from_the_documents(desk):
    got, _ = desk("Where are the places for cars?", PAGES)
    assert "only from the documents" in got


def test_day16_a_piece_has_its_title_in_front(desk):
    got, _ = desk("Where are the places for cars?", PAGES)
    assert "Getting to the office > Cars" in got


def test_day17_a_low_similarity_still_counts(desk):
    got, _ = desk("Where can I leave my automobile?", {"parking": PARKING} | MANY)
    assert "twelve places" in got


def test_day18_a_changed_page_is_read_again(desk):
    desk("When is payday?", PAGES)
    got, _ = desk("When is payday?", PAGES | {"pay": PAGES["pay"].replace("25th", "28th")})
    assert "28th" in got


def test_day20_no_source_no_answer(desk):
    _, screen = desk("When does the canteen open?", PAGES, says="At noon.")
    assert "At noon." not in screen


def test_day21_the_check_counts_only_what_claude_gets(desk):
    _, screen = desk("check", PAGES | MANY, questions=[("parking", "printers coffee plants meetings")])
    assert "0 of 1" in screen
