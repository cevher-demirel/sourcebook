"""Three calls to the model, one question asked three ways."""
import os

import anthropic

from llm.client import NoText, ask

q = "In two sentences, what is a context window?"

try:
    print(ask(q))
    print(ask(q, max_tokens=40, strict=False))  # cut-off text, on purpose
    print(ask(q, output_config={"effort": "low"}))
    print(ask(q, max_tokens=40))  # strict (the default): should raise NoText
except NoText as e:
    print(f"No usable answer: {e.reason}")
except anthropic.BadRequestError as e:
    print(f"Bad request: the API rejected a setting. {e.message}")
except anthropic.NotFoundError:
    print(f"Model not found. Check LLM_MODEL in .env (currently: {os.getenv('LLM_MODEL')})")
except anthropic.AuthenticationError:
    print("Key rejected. Check ANTHROPIC_API_KEY in .env.")
