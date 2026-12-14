"""The shape of one contact record, stated once."""
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

PROMPT = yaml.safe_load(Path("prompts/extractor.yaml").read_text(encoding="utf-8"))


class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None
    title: str | None
    company: str | None
    email: str | None
    phone: str | None


def settings() -> dict:
    """What every extractor call carries: the prompt, the effort, and the shape."""
    return {
        "system": PROMPT["system"],
        "output_config": {
            "effort": PROMPT["effort"],
            "format": {"type": "json_schema", "schema": Contact.model_json_schema()},
        },
    }


if __name__ == "__main__":
    import json

    print(json.dumps(Contact.model_json_schema(), indent=2))
