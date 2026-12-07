"""A three-turn chat that shows input tokens growing with every turn."""
from llm.client import chat

QUESTIONS = [
    "In two sentences, what is a context window?",
    "Why does it fill up in a long chat?",
    "So what do real products do about that?",
]

messages = []
for question in QUESTIONS:
    messages.append({"role": "user", "content": question})
    answer = chat(messages, max_tokens=1000)
    messages.append({"role": "assistant", "content": answer})
    print(answer, "\n")
