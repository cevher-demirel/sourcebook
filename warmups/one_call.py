"""One small call through the client, for testing how failures are handled."""
from llm.client import ask

print(ask("In one sentence, what is a context window?"))
