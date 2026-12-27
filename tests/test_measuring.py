import pytest

from groundtruth import new_questions
from groundtruth.retrieval import coin, duel, read


@pytest.mark.parametrize(
    ("won", "lost", "said"),
    [(3, 1, "62 of 100"), (4, 1, "38 of 100"), (6, 2, "29 of 100"), (8, 1, "4 of 100"), (21, 0, "less than 1 of 100")],
)
def test_coin_matches_the_table(won, lost, said):
    assert coin(won, lost) == said


def test_coin_is_the_same_for_either_side():
    assert coin(1, 4) == coin(4, 1)


def test_duel_counts_only_the_questions_where_they_differ():
    results = {
        "q1": {"both": True, "words": False},
        "q2": {"both": True, "words": True},
        "q3": {"both": False, "words": True},
        "q4": {"both": False, "words": False},
        "q5": {"both": True, "words": False},
    }
    assert duel(results, "both", "words") == (2, 1)


def test_read_takes_two_right_pages_and_skips_comments():
    text = "# a sentence\nconcepts/a, concepts/b | What is a pod?\n\n"
    assert read(text) == [({"concepts/a", "concepts/b"}, "What is a pod?")]


def test_entry_keeps_a_question_in_one_line_without_a_bar():
    new = new_questions.Question(answer="Pods are\nephemeral.", question="Why do pods | containers\n restart?")
    assert new_questions.entry("concepts/workloads/pods/pod-lifecycle", new) == [
        "# Pods are ephemeral.",
        "concepts/workloads/pods/pod-lifecycle | Why do pods / containers restart?",
        "",
    ]


def test_new_questions_stops_when_new_txt_is_still_there(tmp_path, monkeypatch):
    old = tmp_path / "new.txt"
    old.write_text("still reading", encoding="utf-8")
    monkeypatch.setattr(new_questions, "NEW", old)
    monkeypatch.setattr(new_questions, "ask_question", lambda *args: pytest.fail("the model was asked"))
    with pytest.raises(SystemExit):
        new_questions.main()
    assert old.read_text(encoding="utf-8") == "still reading"
