"""Count how often the model calls the tool, per email."""
from warmups.company_tool import EMAILS, ask_with_tool

RUNS = 5

for name in EMAILS:
    calls = sum(len(ask_with_tool(name)) > 2 for _ in range(RUNS))
    print(f"{name:>7}: tool called {calls}/{RUNS}")
