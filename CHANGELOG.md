# Changelog

One entry per tag, newest first. Say what changed and which number it moved,
so a reviewer can see how the system grew. Copy the v0.1 block for each new tag.

## v0.1 · 2026-12-08

### Added

- `llm/client.py`: one client for every model call. `chat()` sends a whole conversation and `ask()` sends a single question. Every call is logged to `logs/calls.jsonl` with its settings, stop reason, tokens, block types and latency.
- Strict text handling: a cut-off, refused or empty answer raises `NoText` instead of being returned as if it were complete.
- `warmups/hello_llm.py`, `warmups/experiments.py` and `warmups/conversation.py`.
- `EXPERIMENTS.md`: every run, with numbers copied from the log.

### Measured

n = 3 runs per setting, 6 of the unchanged request, one prompt, model claude-haiku-5-5.

- Baseline spread: 77–87 tokens out.
- max_tokens=40: cut off at 40 tokens in 3 of 3 runs (stop reason max_tokens).
- max_tokens=2000: 76–79 tokens out, inside the spread. The cap is a ceiling, not a target.
- System prompt: +14 input tokens per request; 102–119 tokens out against 77–87 at baseline, with a thinking block in 3 of 3 runs.
- Effort low / high: inside the spread in 2 of 3 runs each. No effect shown.
- Temperature: rejected with 400 by this model.
- 3-turn chat: input 20, 116, 255 tokens; 391 billed in total, 136 of them sent before.

### Known issues

- One prompt, three runs per setting: observations, not rates.
- Nothing here measures answer quality yet.
- The API reports one output count, so thinking and answer tokens can't be separated per call.
