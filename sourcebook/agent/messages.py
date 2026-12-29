"""Writes to a team. For now, a folder plays the messenger, so nobody gets a real message."""

import csv
from datetime import datetime
from pathlib import Path

SCHEDULE, OUTBOX = Path("data/team/schedule.csv"), Path("logs/outbox")


def send_message(team: str, text: str) -> str:
    """Sends a message to everybody in one team, right away. Nobody can take it back.

    Use it only when the user asks you to tell somebody something. A question like
    "Who do I call?" is no reason to write to anybody. The team is its name alone,
    like Falcon. The text is short, and it only says what the user knows. The user
    reads every message before it goes out, and can say no.
    """
    with SCHEDULE.open() as file:
        teams = [row["team"] for row in csv.DictReader(file)]
    if team not in teams:
        raise ValueError(
            f"There's no team called {team}, so nothing was sent. Give me the name alone, "
            "like Falcon. If you only know the service, its page names the team."
        )
    OUTBOX.mkdir(exist_ok=True, parents=True)
    file = OUTBOX / f"{datetime.now():%Y-%m-%d-%H%M%S-%f}.txt"
    file.write_text(f"To: the {team} team\n\n{text}\n")
    return f"Sent to the {team} team: {text}"
