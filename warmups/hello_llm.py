import os

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment


def ask(prompt: str, max_tokens: int = 400, **options) -> str:
    resp = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
        **options,
    )

    print(f"[{resp.stop_reason}] in={resp.usage.input_tokens} out={resp.usage.output_tokens}")

    return "".join(b.text for b in resp.content if b.type == "text")


q = "In two sentences, what is a context window?"
print(ask(q))
print(ask(q, max_tokens=40))
print(ask(q, output_config={"effort": "low"}))
