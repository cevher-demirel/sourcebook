"""My search for other AI apps, over MCP. They only see what I say about it and what it finds.

uv run python -m sourcebook.server   (an AI app starts this; started by hand, it just waits)
uv run python -m sourcebook.server --team   (also the team's pages and who is on call)
"""
import inspect
import json
import sys
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from sourcebook.agent.schedule import on_call_today as on_call
from sourcebook.search import search

ABOUT = """The official Kubernetes docs: pods, nodes, kubectl, every setting and its default.
They're newer than what you learned, so for any Kubernetes question, search here first,
even if you think you know the answer. Each result starts with the web address of its page.
Always put that address in your answer, so people can check it."""
TEAM = "It also has my team's pages, and on_call says who is on call today."
ADDRESSES = Path("data/addresses.json")
ONE_AT_A_TIME = Lock()


def server_for(team: bool) -> MCPServer:
    """The server for one app. Whether it gets the team's pages is decided when it's set up."""
    about = f"{ABOUT}\n{TEAM}" if team else ABOUT
    addresses = json.loads(ADDRESSES.read_text(encoding="utf-8"))
    server = MCPServer("sourcebook", instructions=about)

    @server.tool(description=about)
    def search_docs(query: str) -> list[str]:
        with ONE_AT_A_TIME:
            found = search(query, team=team)
        return [f"{addresses.get(chunk['page'], chunk['page'])}\n{chunk['text']}" for chunk in found]

    if team:

        @server.tool(name="on_call", description=inspect.getdoc(on_call))
        def on_call_for_apps(team: str) -> str:
            try:
                return on_call(team)
            except ValueError as problem:
                raise ToolError(str(problem)) from problem

    return server


if __name__ == "__main__":
    server_for(team="--team" in sys.argv[1:]).run(transport="stdio")
