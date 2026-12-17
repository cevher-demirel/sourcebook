"""The shape of one contact record, stated once."""
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

MIN_PHONE_DIGITS = 7
PROMPT = yaml.safe_load(Path("prompts/extractor.yaml").read_text(encoding="utf-8"))


class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None
    title: str | None
    company: str | None
    email: str | None
    phone: str | None

    @field_validator("phone")
    @classmethod
    def drop_short_phone(cls, value: str | None) -> str | None:
        """Too few digits to dial, such as an extension on its own, means no phone."""
        if value is not None and sum(ch.isdigit() for ch in value) < MIN_PHONE_DIGITS:
            return None
        return value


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
