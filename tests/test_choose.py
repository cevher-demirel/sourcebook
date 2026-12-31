import runpy

import pytest

import sourcebook.__main__ as app
from sourcebook.choose import WAYS, choose

QUESTION = "How long is the grace period?"


@pytest.fixture
def ran(monkeypatch):
    """Run the program without Claude. It gives back which ways were taken."""
    taken = []

    def fake_answer(question, ranked=app.one_search, team=False):
        taken.append(("workflow" if ranked is app.in_steps else "search", question, team))
        return "30 seconds. [1]", [{"page": "concepts/pods", "quote": "30 seconds"}]

    def fake_agent(question, team=False, show=False, memory=None):
        assert show
        taken.append(("agent", question, team))
        return "Call Ann Lee. [1]", [{"page": "team/on-call/falcon", "quote": "Ann Lee"}]

    monkeypatch.setattr(app, "answer", fake_answer)
    monkeypatch.setattr(app, "agent_answer", fake_agent)

    def run(*words):
        monkeypatch.setattr("sys.argv", ["sourcebook", *words])
        app.main()
        return taken

    return run


def no_rule(question, team=False):
    raise AssertionError("the rule was asked")


def test_the_three_ways():
    assert WAYS == ("search", "workflow", "agent")


def test_without_team_its_always_the_workflow():
    assert choose("Customers can't pay. Who do I call?") == "workflow"
    assert choose(QUESTION) == "workflow"


@pytest.mark.parametrize("way", WAYS)
def test_the_rule_picks_the_way(ran, monkeypatch, capsys, way):
    asked = []
    monkeypatch.setattr(app, "choose", lambda question, team=False: asked.append((question, team)) or way)
    assert ran("--team", QUESTION) == [(way, QUESTION, True)]
    assert asked == [(QUESTION, True)]
    printed = capsys.readouterr()
    assert f"way: {way}" in printed.err
    assert "way:" not in printed.out


@pytest.mark.parametrize("way", WAYS)
def test_with_an_option_i_pick_the_way(ran, monkeypatch, capsys, way):
    monkeypatch.setattr(app, "choose", no_rule)
    assert ran(f"--{way}", QUESTION) == [(way, QUESTION, False)]
    assert f"way: {way}" in capsys.readouterr().err


@pytest.mark.parametrize("words", [["--serach", QUESTION], ["--search", "--agent", QUESTION], ["--team"]])
def test_a_wrong_command_stops_before_it_costs_anything(ran, monkeypatch, words):
    monkeypatch.setattr(app, "choose", no_rule)
    with pytest.raises(SystemExit) as stopped:
        ran(*words)
    assert stopped.value.code


def test_a_chat_never_asks_the_rule(ran, monkeypatch):
    monkeypatch.setattr(app, "choose", no_rule)
    lines = iter(["Who do I call?", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(lines))
    assert ran("--team", "--chat") == [("agent", "Who do I call?", True)]


@pytest.mark.filterwarnings("ignore:.*found in sys.modules:RuntimeWarning")
def test_choose_prints_only_the_way(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["choose", QUESTION])
    runpy.run_module("sourcebook.choose", run_name="__main__")
    assert capsys.readouterr().out == "workflow\n"
