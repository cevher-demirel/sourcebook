"""The prices that the course's groundtruth/cards.py expects, in dollars per million tokens, from my client."""
from llm.client import PRICES_PER_MTOK

PRICES = {model: (float(price_in), float(price_out)) for model, (price_in, price_out) in PRICES_PER_MTOK.items()}
