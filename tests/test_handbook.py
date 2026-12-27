"""The tests that came with handbook.py. All of them are green. Nothing here calls Claude."""

import re
import runpy
import shutil
import sys
import zlib
from pathlib import Path

import fastembed
import numpy as np
import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

SAME = [  # my pretend model for the numbers knows that these words belong together
    {"vacation", "holiday", "holidays"},
    {"car", "cars", "park", "parking"},
    {"stolen", "lost", "gone"},
    {"conference", "course", "courses", "learning"},
]


class PretendModel:
    """Two texts about the same thing are similar: 0.74. All the others get 0.
    The real one is as careful: "Where can I park my car?" and the right page get only 0.64."""

    def __init__(self, *args, **options):
        pass

    def embed(self, texts, **options):
        for text in texts:
            row = np.zeros(400)
            words = set(re.findall(r"[a-z]+", text.lower()))
            row[: len(SAME)] = [bool(words & same) for same in SAME]
            row[10 + zlib.crc32(text.encode()) % 390] = 0.6  # what only this text has
            yield row / np.linalg.norm(row)

    def query_embed(self, query, **options):
        return self.embed([query] if isinstance(query, str) else query)

    passage_embed = embed


def words_in(content) -> str:
    """All the text that Claude gets in a message, whether it's a string, blocks or documents."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        parts = [content.get(name) for name in ("title", "text", "data", "source", "content")]
        return "\n\n".join(words_in(part) for part in parts if part)
    return "\n\n".join(words_in(block) for block in content or [])


@pytest.fixture
def desk(monkeypatch, tmp_path, capsys):
    """desk("Where can I park?", {"office": "# The office\\n\\n## Cars\\n\\nBehind the building."})
    runs the program once with this question, and the handbook has only these pages.
    It gives back everything that Claude got, as one text, and the screen.
    Call it twice in one test with other pages: that's a handbook that somebody has changed.

    says: Claude's answer.
    quotes: words from a page. Claude says that its answer is from there, but only when the
    program sends documents with citations. Without that, Claude can't show its source.

    desk("check", pages, questions="office | Where can I park?") runs the check instead."""
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "samples/handbook"
    folder.mkdir(parents=True)
    monkeypatch.setattr(fastembed, "TextEmbedding", PretendModel)
    prompts = Path(__file__).parents[1] / "prompts"  # when the program reads its rule from there
    if prompts.is_dir():
        shutil.copytree(prompts, tmp_path / "prompts")

    def run(question, pages, says="All is well.", quotes=None, questions=""):
        for old in folder.glob("*.md"):
            old.unlink()
        for name, text in pages.items():
            (folder / f"{name}.md").write_text(text)
        (tmp_path / "samples/handbook_questions.txt").write_text(questions)
        got = []

        def create(self, **request):
            content = request["messages"][-1]["content"]
            got.append(f"{words_in(request.get('system', ''))}\n\n{words_in(content)}")
            block = {"type": "text", "text": says}
            sent = [] if isinstance(content, str) else content
            sent = [one for one in sent if one.get("citations")]
            for n, one in enumerate(sent):
                if quotes and quotes in words_in(one):
                    if one["type"] == "document":
                        place = {"type": "char_location", "document_index": n}
                        place |= {"document_title": one.get("title")}
                        place |= {"start_char_index": 0, "end_char_index": len(quotes)}
                    else:
                        place = {"type": "search_result_location", "search_result_index": n}
                        place |= {"source": one["source"], "title": one.get("title")}
                        place |= {"start_block_index": 0, "end_block_index": 1}
                    block["citations"] = [place | {"cited_text": quotes}]
            reply = {"id": "msg_1", "type": "message", "role": "assistant", "content": [block]}
            reply |= {"model": request["model"], "stop_reason": "end_turn"}
            return Message.model_validate(
                reply | {"usage": {"input_tokens": 9, "output_tokens": 9}}
            )

        monkeypatch.setattr(Messages, "create", create)
        monkeypatch.setattr(sys, "argv", ["handbook", *question.split()])
        sys.modules.pop("warmups.handbook", None)
        goodbye = ""
        try:
            runpy.run_module("warmups.handbook", run_name="__main__")
        except SystemExit as end:
            goodbye = str(end.code or "")
        return "\n\n".join(got), capsys.readouterr().out + goodbye

    return run


OFFICE = "# The office\n\n## Cars\n\nThere are twelve places for cars behind the building.\n"
COFFEE = "# Coffee\n\n## The display\n\nE-41 means that the pump is broken.\n"
PAY = "# Salary\n\n## When it comes\n\nYou get your salary on the 25th.\n"
PAGES = {"office": OFFICE, "coffee": COFFEE, "pay": PAY}
MANY = {f"list-{n}": f"# List {n}\n\nNumber {n} on the list.\n" for n in range(12)}
# PAGES | MANY is a handbook with 15 pages. With PAGES alone, every page is found.


def test_claude_gets_the_right_page(desk):
    got, screen = desk("What does E-41 mean?", PAGES, says="The pump is broken.", quotes="E-41")
    assert "the pump is broken" in got and "What does E-41 mean?" in got


def test_i_see_the_answer_and_its_page(desk):
    got, screen = desk("What does E-41 mean?", PAGES, says="The pump is broken.", quotes="E-41")
    assert "The pump is broken." in screen and "coffee" in screen


def test_a_date(desk):
    got, screen = desk("When do I get my salary?", PAGES, says="On the 25th.", quotes="the 25th")
    assert "On the 25th." in screen


def test_the_check_counts(desk):
    questions = "coffee | What does E-41 mean?\npay | When do I get my salary?\n"
    got, screen = desk("check", PAGES, questions=questions)
    assert "2 of 2" in screen


TRAVEL = "# Travel\n\n## Hotels\n\n" + "Book early. " * 14 + "A hotel may cost up to 120 euros a night.\n"


def test_a_sentence_stays_whole(desk):
    got, _ = desk("What may a hotel cost?", PAGES | {"travel": TRAVEL})
    assert "A hotel may cost up to 120 euros a night." in got


def test_a_piece_has_its_title_in_front(desk):
    got, _ = desk("What may a hotel cost?", PAGES | {"travel": TRAVEL})
    assert "Travel > Hotels" in got


def test_a_low_similarity_still_counts(desk):
    got, _ = desk("Where do I park?", PAGES | MANY)
    assert "twelve places" in got


def test_the_rule_says_only_from_the_documents(desk):
    got, _ = desk("When does the canteen open?", PAGES)
    assert "only from the documents" in got


def test_a_changed_page_is_read_again(desk):
    desk("When do I get my salary?", PAGES)
    got, _ = desk("When do I get my salary?", PAGES | {"pay": PAY.replace("25th", "28th")})
    assert "28th" in got


def test_no_source_no_answer(desk):
    _, screen = desk("When does the canteen open?", PAGES, says="At noon.")
    assert "At noon." not in screen


def test_the_check_counts_only_what_claude_gets(desk):
    _, screen = desk("check", PAGES | MANY, questions="office | Number on the list?\n")
    assert "0 of 1" in screen
