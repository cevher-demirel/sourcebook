import sys

from sourcebook import search

CHUNKS = [
    {"id": "pod-lifecycle#3", "page": "pod-lifecycle", "section": "Termination", "text": "The grace period is 30 seconds."},
    {"id": "pods/_index#1", "page": "pods/_index", "section": "Pods", "text": "A pod is a group of containers."},
]


def run(monkeypatch, capsys, *args: str) -> str:
    monkeypatch.setattr(search, "search", lambda question: CHUNKS)
    monkeypatch.setattr(sys, "argv", ["search", *args])
    search.main()
    return capsys.readouterr().out


def test_lists_the_chunks_in_order(monkeypatch, capsys):
    shown = run(monkeypatch, capsys, "How long is the grace period?")
    assert shown.index("1. pod-lifecycle#3") < shown.index("2. pods/_index#1")
    assert "30 seconds" not in shown


def test_text_shows_what_the_model_gets(monkeypatch, capsys):
    shown = run(monkeypatch, capsys, "--text", "How long is the grace period?")
    assert "The grace period is 30 seconds." in shown
