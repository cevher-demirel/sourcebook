"""Run one prompt under different settings and compare each run with a baseline."""
import anthropic

from llm.client import NoText, ask

QUESTION = "In two sentences, what is a context window?"

RUNS = {
    "baseline": {},
    "baseline again": {},
    "max_tokens=40": {"max_tokens": 40, "strict": False},
    "max_tokens=2000": {"max_tokens": 2000},
    "system prompt": {"system": "Explain it to a ten-year-old."},
    "effort low": {"output_config": {"effort": "low"}},
    "effort high": {"output_config": {"effort": "high"}},
    "temperature 0.2": {"extra_body": {"temperature": 0.2}},
}

for name, change in RUNS.items():
    print(f"\n--- {name} ---")
    try:
        print(ask(QUESTION, **change))
    except anthropic.BadRequestError as e:
        print(f"rejected: {e.status_code} {e.message}")
    except NoText as e:
        print(f"no usable answer: {e.reason}")
