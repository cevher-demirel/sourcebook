import asyncio
import inspect
import json
import time

import pytest
from mcp import Client

from sourcebook import server
from sourcebook.addresses import web_address
from sourcebook.agent import schedule

POD = "concepts/workloads/pods/pod-lifecycle"
TEAM_PAGE = "team/services/payments"
FOUND = [
    {"page": POD, "text": "Pods follow a defined lifecycle."},
    {"page": TEAM_PAGE, "text": "The Falcon team looks after payments."},
]


@pytest.fixture(autouse=True)
def searches(tmp_path, monkeypatch):
    asked = []

    def fake_search(question, team=False):
        asked.append((question, team))
        return FOUND if team else FOUND[:1]

    addresses = tmp_path / "addresses.json"
    addresses.write_text(json.dumps({POD: web_address(POD)}), encoding="utf-8")
    monkeypatch.setattr(server, "ADDRESSES", addresses)
    monkeypatch.setattr(server, "search", fake_search)
    return asked


def with_app(team, use):
    async def connect():
        async with Client(server.server_for(team)) as app:
            return await use(app)

    return asyncio.run(connect())


def cards(team):
    async def read(app):
        return app.instructions, {tool.name: tool for tool in (await app.list_tools()).tools}

    return with_app(team, read)


def call(team, name, arguments):
    async def use(app):
        got = await app.call_tool(name, arguments)
        return bool(got.is_error), [part.text for part in got.content]

    return with_app(team, use)


def test_without_my_team_there_is_only_the_search():
    instructions, tools = cards(team=False)
    assert set(tools) == {"search_docs"}
    assert instructions == tools["search_docs"].description == server.ABOUT


def test_with_my_team_both_texts_say_so():
    instructions, tools = cards(team=True)
    assert set(tools) == {"search_docs", "on_call"}
    assert instructions == tools["search_docs"].description == f"{server.ABOUT}\n{server.TEAM}"


def test_on_call_keeps_the_card_from_day_24():
    _, tools = cards(team=True)
    assert tools["on_call"].description == inspect.getdoc(schedule.on_call_today)
    assert tools["on_call"].input_schema["required"] == ["team"]


def test_every_result_begins_with_the_address_of_its_page(searches):
    failed, texts = call(False, "search_docs", {"query": "pod lifecycle"})
    assert not failed
    assert texts == [f"https://kubernetes.io/docs/{POD}/\nPods follow a defined lifecycle."]
    assert searches == [("pod lifecycle", False)]


def test_a_team_page_has_its_name_instead(searches):
    _, texts = call(True, "search_docs", {"query": "who looks after payments"})
    assert texts[1] == f"{TEAM_PAGE}\nThe Falcon team looks after payments."
    assert searches == [("who looks after payments", True)]


def test_the_app_cannot_open_the_team_pages_itself(searches):
    call(False, "search_docs", {"query": "payments", "team": True})
    assert all(team is False for _, team in searches)


def test_the_app_can_read_what_was_wrong_with_the_team_name(tmp_path, monkeypatch):
    plan = tmp_path / "schedule.csv"
    plan.write_text("team,mon to thu,fri to sun\nOtter,Tomás Rivera,Tomás Rivera\n", encoding="utf-8")
    monkeypatch.setattr(schedule, "SCHEDULE", plan)
    failed, texts = call(True, "on_call", {"team": "payments"})
    assert failed
    assert "There's no team called 'payments'" in texts[0]
    failed, texts = call(True, "on_call", {"team": "Otter"})
    assert not failed
    assert "Tomás Rivera" in texts[0]


def test_one_search_waits_for_the_other(monkeypatch):
    running, most = [], []

    def slow_search(question, team=False):
        running.append(question)
        most.append(len(running))
        time.sleep(0.02)
        running.remove(question)
        return FOUND[:1]

    async def four_at_once(app):
        await asyncio.gather(*(app.call_tool("search_docs", {"query": str(n)}) for n in range(4)))

    monkeypatch.setattr(server, "search", slow_search)
    with_app(False, four_at_once)
    assert most == [1, 1, 1, 1]


def test_the_server_prints_nothing(capsys):
    call(True, "search_docs", {"query": "pods"})
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    ("page", "address"),
    [
        (POD, f"https://kubernetes.io/docs/{POD}/"),
        ("concepts/workloads/pods/_index", "https://kubernetes.io/docs/concepts/workloads/pods/"),
        ("_index", "https://kubernetes.io/docs/"),
    ],
)
def test_the_web_address_of_a_page(page, address):
    assert web_address(page) == address


def test_a_search_that_fails_is_an_error(monkeypatch):
    def broken(question, team=False):
        raise RuntimeError("The index is empty.")

    monkeypatch.setattr(server, "search", broken)
    failed, _ = call(False, "search_docs", {"query": "pods"})
    assert failed


def test_another_app_cannot_send_messages():
    _, tools = cards(team=True)
    assert "send_message" not in tools
