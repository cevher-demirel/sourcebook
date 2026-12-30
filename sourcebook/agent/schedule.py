"""Who is on call today? That changes every few days, so it isn't in the documents."""

import csv
from datetime import date
from pathlib import Path

SCHEDULE = Path("data/team/schedule.csv")


def on_call_today(team: str) -> str:
    """Says who is on call today for one team, with their phone number.

    Use it when someone asks who to call: the documents say which team looks after a service,
    but not who is on call, because that changes every few days.
    The team is its name alone, like Falcon, not "Falcon team" and not a service like payments.
    If you only know the service, search the documents first: its page names the team.
    """
    with SCHEDULE.open(encoding="utf-8") as file:
        teams = {row["team"]: row for row in csv.DictReader(file)}
    if team not in teams:
        raise ValueError(
            f"There's no team called {team!r}. Give the team's name alone, like Falcon. "
            "If you only know the service, search the documents first: its page names the team."
        )
    today = "fri to sun" if date.today().weekday() > 3 else "mon to thu"
    return f"On call today for the {team} team: {teams[team][today]}."
