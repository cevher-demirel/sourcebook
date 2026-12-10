# Experiments

## Day 7: one prompt, one setting changed at a time

### Conditions
- Prompt (word for word): "In two sentences, what is a context window?"
- Model: claude-haiku-5-5 (as reported by the API), run on 2026-12-07
- Baseline: default settings, max_tokens=400, no system prompt
- Script: `uv run python -m warmups.experiments`, run 3 times (passes 1–3)
- Spread: the baseline's 6 runs gave 77–87 tokens out. Every finding below is read against this.

### Pass 1
| Setting | Stop reason | In | Out | Blocks | Latency (s) | Finding |
|---|---|---|---|---|---|---|
| baseline | end_turn | 20 | 87 | text | 1.256 | reference run |
| baseline again | end_turn | 20 | 83 | text | 0.858 | gap of 4 from the first baseline, nothing changed |
| max_tokens=40 | max_tokens | 20 | 40 | text | 0.609 | cut off at the cap, mid-sentence |
| max_tokens=2000 | end_turn | 20 | 76 | text | 0.752 | 1 below the spread: noise, not an effect |
| system prompt | end_turn | 34 | 119 | thinking, text | 0.987 | +14 in; 32 over the spread's top, incl. thinking |
| effort low | end_turn | 20 | 78 | text | 0.789 | inside the spread |
| effort high | end_turn | 20 | 89 | text | 0.845 | 2 over the spread's top: noise, not an effect |

### Pass 2: which results came back?
| Setting | Stop reason | In | Out | Blocks | Latency (s) | Finding |
|---|---|---|---|---|---|---|
| baseline | end_turn | 20 | 81 | text | 1.280 | inside the spread |
| baseline again | end_turn | 20 | 77 | text | 0.888 | gap of 4 again |
| max_tokens=40 | max_tokens | 20 | 40 | text | 0.567 | again cut at 40 |
| max_tokens=2000 | end_turn | 20 | 79 | text | 0.889 | again inside |
| system prompt | end_turn | 34 | 119 | thinking, text | 1.066 | again over (32 over the top), thinking again |
| effort low | end_turn | 20 | 93 | text | 0.842 | 6 over the top this time; inside in passes 1 and 3: a hint only |
| effort high | end_turn | 20 | 86 | text | 0.931 | inside this time |

### Pass 3
| Setting | Stop reason | In | Out | Blocks | Latency (s) | Finding |
|---|---|---|---|---|---|---|
| baseline | end_turn | 20 | 79 | text | 1.233 | inside the spread |
| baseline again | end_turn | 20 | 77 | text | 0.825 | gap of 2 |
| max_tokens=40 | max_tokens | 20 | 40 | text | 0.583 | again cut at 40 (3 of 3) |
| max_tokens=2000 | end_turn | 20 | 79 | text | 0.814 | again inside |
| system prompt | end_turn | 34 | 102 | thinking, text | 1.035 | again over (15 over the top), thinking again (3 of 3) |
| effort low | end_turn | 20 | 78 | text | 0.822 | again inside |
| effort high | end_turn | 20 | 85 | text | 0.745 | again inside |
| temperature 0.2 | rejected (400) | – | – | – | – | "temperature: Extra inputs are not permitted". Not in the log; copied from the terminal. |

### What came back (n = 3 runs per setting, 6 of the unchanged request)
- **max_tokens=40:** cut off at exactly 40 tokens in 3 of 3 runs. A finding.
- **max_tokens=2000:** 76, 79, 79 against 77–87. No effect: the cap is a ceiling, and the answer never came near 400.
- **System prompt:** +14 input tokens on every request; 119, 119, 102 tokens out against 77–87, with a thinking block in 3 of 3 runs. The extra output is thinking, not a longer answer.
- **Effort low / high:** inside the spread in 2 of 3 runs each (low went to 93 once, high to 89 once). No effect shown.
- **Temperature:** rejected with 400 by this model.
- **Latency (a hint):** the max_tokens=40 run was fastest in every pass (0.57–0.61 s against 0.75–1.28 s). The first call of each pass was always the slowest (about 1.25 s), even though it was the same request as the second; position in the run moved latency, not a setting.

### Conversation (3 turns)
Script: `uv run python -m warmups.conversation`, max_tokens=1000.

| Request | Messages sent | Stop reason | Input tokens | Output tokens | Blocks |
|---|---|---|---|---|---|
| 1 | 1 | end_turn | 20 | 81 | text |
| 2 | 3 | end_turn | 116 | 263 | thinking, text |
| 3 | 5 | end_turn | 255 | 419 | thinking, text |

Total input billed: 391. 136 of those tokens had been sent before.

The first attempt used max_tokens=400: request 3 (266 in) stopped at 400 tokens out with stop reason max_tokens, and `chat` raised `NoText` instead of adding a cut-off answer to the conversation. The cap was raised to 1000 for this script.

### Limits
- One prompt, three runs per setting: observations, not rates.
- Nothing here measures answer quality yet.

## Day 8: glossary prompt, old vs new

- Prompt (old): "In two sentences, what is {term}?"
- Prompt (new): system prompt with a role, rules and an output format; the user message is the bare term (`warmups/hello_llm.py` at commit 7a96d5f, then one line changed)
- Checks, written before the prompt changed (`warmups/checks.py`): topic (mentions "model"), two_sentences (exactly two sentence endings), labels (exactly two lines, starting "What it is:" and "Why it matters:")
- Terms: a context window, a token, temperature, attention. 5 runs each, per prompt.
- Model: claude-haiku-5-5, run on 2026-12-09

### Building the system prompt (temperature only, 5 runs each)
| Prompt | topic | two_sentences | labels | Tokens in | Stop reason |
|---|---|---|---|---|---|
| Old question | 0/5 | 5/5 | 0/5 | 20 | end_turn |
| + Role | 5/5 | 0/5 | 0/5 | 31 | max_tokens (400 out, all 5) |
| + Rules | 5/5 | 5/5 | 0/5 | 90 | end_turn |
| + Format | 5/5 | 5/5 | 5/5 | 119 | end_turn |

### Pass 1 (before the line-break rule)
| Term | topic old→new | two_sentences old→new | labels old→new |
|---|---|---|---|
| a context window | 5→5 | 5→5 | 0→5 |
| a token | 5→5 | 5→5 | 0→5 |
| temperature | 0→5 | 5→5 | 0→5 |
| attention | 0→5 | 5→5 | 0→5 |

### Pass 2 (after "Output format: two lines, each starting with its label.")
| Term | topic old→new | two_sentences old→new | labels old→new |
|---|---|---|---|
| a context window | 5→5 | 5→5 | 0→5 |
| a token | 5→5 | 5→5 | 0→5 |
| temperature | 0→5 | 5→5 | 0→5 |
| attention | 0→5 | 5→5 | 0→5 |

### What the runs show
- Topic: better on 2 of 4 terms (temperature, attention: 0→5), the same on 2 (a context window, a token: 5→5). Attention was not used to tune the prompt.
- Two sentences: the same on all 4 terms (5→5).
- Labels: 20 of 20 before the line-break rule, 20 of 20 after. These runs show no difference; the line was kept because it states the layout instead of relying on the example.
- Role only: right subject on 5 of 5, but all 5 replies hit max_tokens at 400 tokens out. The "two sentences" instruction left with the old question.
- Control: the old prompt, unchanged, gave the same counts in both passes.
- Cost per call, from the log: tokens in 19–20 (old) vs 118–119 (new, pass 1) and 129–130 (new, pass 2); tokens out 68–94 (old) vs 95–145 (new).
- Not measured: whether sentence two really says why the term matters, and whether "no analogies" held. No check covers them.
- Five runs per term and prompt, one model. Observations, not rates.
