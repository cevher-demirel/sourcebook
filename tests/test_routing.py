import json
from types import SimpleNamespace

import pytest

import llm.client as client
from sourcebook import choose as rule


@pytest.fixture
def claude(tmp_path, monkeypatch):
    """A pretend Claude: it says what the test wants, and keeps the requests it got."""
    got = []

    def says(text, stop_reason="end_turn"):
        def send(messages, **request):
            got.append({"messages": messages, **request})
            return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])

        monkeypatch.setattr(client, "send", send)
        return got

    prompt = tmp_path / "choose.md"
    prompt.write_text("Which way fits? Tomás", encoding="utf-8")
    monkeypatch.setattr(rule, "PROMPT", prompt)
    return says


@pytest.mark.parametrize("way", ["workflow", "agent"])
def test_claude_names_the_way(claude, way):
    got = claude(json.dumps({"way": way}))
    assert rule.choose("Whose job is that today?", team=True) == way
    assert got[0]["system"] == "Which way fits? Tomás"
    assert got[0]["messages"] == [{"role": "user", "content": "Whose job is that today?"}]


def test_the_form_allows_only_two_ways(claude):
    got = claude('{"way": "agent"}')
    rule.choose("Whose job is that today?", team=True)
    schema = got[0]["output_config"]["format"]["schema"]
    assert schema["properties"]["way"]["enum"] == ["workflow", "agent"]
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize(
    ("text", "stop_reason"),
    [('{"way": "ag', "max_tokens"), ("", "refusal"), ("", "end_turn"), ('{"way": "phone"}', "end_turn")],
)
def test_without_a_clear_answer_its_the_agent(claude, text, stop_reason):
    claude(text, stop_reason)
    assert rule.choose("Whose job is that today?", team=True) == "agent"


def test_without_team_claude_isnt_asked(claude):
    got = claude('{"way": "agent"}')
    assert rule.choose("Whose job is that today?") == "workflow"
    assert got == []
