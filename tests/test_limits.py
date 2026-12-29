import json
from types import SimpleNamespace as Block

import pytest

import sourcebook.__main__ as app
from sourcebook.agent import loop, tools, trace

USAGE = {"model": "claude-haiku-5-5", "usage": Block(input_tokens=1000, output_tokens=100)}


def wants(name="search_docs", **arguments):
    call = Block(type="tool_use", id="call0", name=name, input=arguments or {"query": "payments"})
    return Block(stop_reason="tool_use", content=[call], **USAGE)


def says(text="What I found so far."):
    return Block(stop_reason="end_turn", content=[Block(type="text", text=text, citations=[])], **USAGE)


@pytest.fixture
def claude(tmp_path, monkeypatch):
    monkeypatch.setattr(trace, "TRACE", tmp_path / "trace.jsonl")
    monkeypatch.setattr(tools, "LOG", tmp_path / "tools.jsonl")
    monkeypatch.setattr(tools, "search", lambda query, team=False: [])
    asked = []

    def script(*replies):
        replies = list(replies)

        def fake_send(messages, **options):
            asked.append({"messages": [dict(message) for message in messages], **options})
            return replies.pop(0)

        monkeypatch.setattr(loop, "send", fake_send)
        return asked

    return script


def steps(file):
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def test_the_last_call_gets_no_tools_and_the_last_word(claude, monkeypatch):
    monkeypatch.setitem(loop.LIMITS, "steps", 3)
    asked = claude(wants(), wants(), says())
    loop.research("Who looks after the parking garage?")
    assert len(asked) == 3
    assert "tool_choice" not in asked[1]
    assert asked[2]["tool_choice"] == {"type": "none"}
    assert asked[2]["tools"] == asked[0]["tools"]
    assert asked[2]["messages"][-1] == {"role": "user", "content": loop.LAST_WORD.read_text(encoding="utf-8")}


def test_a_tool_asked_for_in_the_last_call_never_runs(claude, monkeypatch):
    monkeypatch.setitem(loop.LIMITS, "steps", 1)
    claude(wants())
    monkeypatch.setattr(tools, "search", lambda query, team=False: pytest.fail("a tool ran"))
    with pytest.raises(loop.NoText):
        loop.research("Who do I call?")


def test_used_up_cents_make_the_next_call_the_last(claude, monkeypatch):
    monkeypatch.setitem(loop.LIMITS, "cents", 0.01)
    asked = claude(wants(), says())
    loop.research("Who do I call?")
    assert len(asked) == 2
    assert asked[1]["tool_choice"] == {"type": "none"}


def test_only_claudes_seconds_count(claude, monkeypatch):
    clock = iter([0, 20, 20, 25])
    monkeypatch.setattr(loop.time, "monotonic", lambda: next(clock))
    monkeypatch.setitem(loop.LIMITS, "seconds", 25)
    asked = claude(wants(), says())
    loop.research("Who do I call?")
    assert "tool_choice" not in asked[1]


def test_used_up_seconds_make_the_next_call_the_last(claude, monkeypatch):
    clock = iter([0, 31, 31, 32])
    monkeypatch.setattr(loop.time, "monotonic", lambda: next(clock))
    asked = claude(wants(), says())
    loop.research("Who do I call?")
    assert asked[1]["tool_choice"] == {"type": "none"}


def test_every_step_leaves_a_line_and_the_last_says_why(claude, monkeypatch):
    monkeypatch.setitem(loop.LIMITS, "steps", 2)
    claude(wants(), says())
    loop.research("Who do I call?")
    lines = steps(trace.TRACE)
    assert [line["stopped"] for line in lines] == [None, "steps"]
    assert lines[0]["run"] == lines[1]["run"]
    assert lines[0]["tools"][0]["tool"] == "search_docs"
    assert lines[0]["cents"] == pytest.approx(0.015)


def test_without_a_limit_the_trace_keeps_claudes_stop_reason(claude):
    claude(says())
    loop.research("Who do I call?")
    assert steps(trace.TRACE)[-1]["stopped"] == "end_turn"


def test_each_question_is_a_run_of_its_own(claude):
    claude(says(), says())
    loop.research("One?")
    loop.research("Two?")
    first, second = steps(trace.TRACE)
    assert first["run"] != second["run"]


def message_call():
    return Block(id="call0", name="send_message", input={"team": "Falcon", "text": "Customers can't pay."})


def test_without_ask_it_is_a_no(claude, monkeypatch):
    monkeypatch.setattr(tools, "send_message", lambda team, text: pytest.fail("it was sent"))
    result = tools.run([tools.send_message], message_call())
    assert result["content"] == tools.NO
    assert result["is_error"] is True


def test_a_no_sends_nothing_and_a_yes_sends(claude, monkeypatch):
    sent = []

    def send_message(team, text):
        sent.append((team, text))
        return f"Sent to the {team} team: {text}"

    seen = []

    def no(name, arguments):
        seen.append(name)
        return False

    assert tools.run([send_message], message_call(), ask=no)["content"] == tools.NO
    assert sent == []
    tools.run([send_message], message_call(), ask=lambda name, arguments: True)
    assert sent == [("Falcon", "Customers can't pay.")]
    assert seen == ["send_message"]


def test_reading_tools_never_ask(claude):
    def never(name, arguments):
        pytest.fail("it asked")

    result = tools.run([lambda query: []], Block(id="c", name="<lambda>", input={"query": "x"}), ask=never)
    assert result["content"] == "Nothing found."


@pytest.mark.parametrize(("typed", "yes"), [("y", True), ("Y ", True), ("", False), ("yes", False), ("n", False)])
def test_only_a_y_is_a_yes(monkeypatch, capsys, typed, yes):
    monkeypatch.setattr("builtins.input", lambda prompt: typed)
    assert app.yes_or_no("send_message", {"team": "Falcon", "text": "Customers can't pay."}) is yes
    shown = capsys.readouterr().out
    assert "send_message" in shown
    assert "team: Falcon" in shown
    assert "text: Customers can't pay." in shown


def test_nobody_typing_is_a_no(monkeypatch):
    def nobody(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", nobody)
    assert app.yes_or_no("send_message", {"team": "Falcon", "text": "x"}) is False


def test_only_a_shown_run_can_say_yes(monkeypatch):
    given = []
    monkeypatch.setattr(app, "research", lambda question, team, show, ask, before=(): given.append(ask) or [])
    app.agent_answer("Who do I call?", team=True, show=False)
    app.agent_answer("Who do I call?", team=True, show=True)
    assert given == [None, app.yes_or_no]


def test_the_steps_before_an_error_stay_in_the_trace(claude, monkeypatch):
    replies = [wants()]

    def fake_send(messages, **options):
        if not replies:
            raise RuntimeError("no internet")
        return replies.pop(0)

    monkeypatch.setattr(loop, "send", fake_send)
    with pytest.raises(RuntimeError):
        loop.research("Who do I call?")
    [line] = steps(trace.TRACE)
    assert line["stopped"] is None


def test_every_message_needs_a_yes_of_its_own(claude):
    sent = []

    def send_message(team, text):
        sent.append(text)
        return f"Sent to the {team} team: {text}"

    def only_about_paying(name, arguments):
        return "pay" in arguments["text"]

    calls = [
        Block(id=f"call{n}", name="send_message", input={"team": "Falcon", "text": text})
        for n, text in enumerate(["Customers can't pay.", "It's still broken."])
    ]
    results = [tools.run([send_message], call, ask=only_about_paying) for call in calls]
    assert sent == ["Customers can't pay."]
    assert results[1]["content"] == tools.NO


def test_the_trace_can_be_read(claude, capsys):
    claude(wants(), says())
    loop.research("Who do I call?")
    trace.show(trace.runs()[-1])
    screen = capsys.readouterr().out
    assert "Who do I call?" in screen
    assert "search_docs: payments" in screen
    assert "2 steps" in screen
    assert "Claude thought that it was finished" in screen
