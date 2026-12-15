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

## Day 9: contact extractor, prompt versions

- Prompt file: `prompts/extractor.yaml` (one commit per version). Runner: `uv run python -m warmups.extract`.
- Trial set: 5 invented emails (`warmups/trials.yaml`), expected records written before any run. 5 runs per email, 25 calls per version.
- Parsed: the whole reply is one JSON object. Matched: the record equals the expected one, field for field.
- Model: claude-haiku-5-5, run on 2026-12-11 (v1–v7) and 2026-12-14 (v8)

| Version | What changed | Parsed /25 | Matched /25 | Tokens in (tidy) | Output tokens | Thinking tokens | Seconds |
|---|---|---|---|---|---|---|---|
| v1 | baseline | 0 | 0 | 209 | 4920 | 2893 | 29.9 |
| v2 | "a program reads your reply, so..." | 25 | 15 | 249 | 4127 | 2489 | 26.2 |
| tags | email wrapped in `<email>` tags | 25 | 15 | 257 | 3702 | 2061 | 23.6 |
| v3 | data, not instructions | 25 | 15 | 294 | 1878 | 236 | 18.3 |
| v4 | + the reason | 25 | 20 | 339 | 1863 | 185 | 15.3 |
| v5 | one example (all fields filled) | 25 | 17 | 498 | 3198 | 1553 | 23.5 |
| v6 | second example, with nulls | 25 | 25 | 579 | 1782 | 147 | 15.1 |
| v7 | missing field is null, + reason | 25 | 25 | 621 | 2312 | 677 | 18.1 |
| v8 | effort low | 25 | 25 | 621 | 1635 | 0 | 16.5 |

### What the runs show
- v1: every reply was wrapped in a ```` ```json ```` fence, so nothing parsed.
- v2: forward returned `"phone": null` in every run: the model followed Lena's note to Sam. first-name returned "Priya Raman" and "Northwind Tools", worked out from the email address.
- Tags alone: no change, run twice (15/25 both times).
- v3, the bare rule: forward still 0/5. Thinking fell from 2061 to 236 tokens, and first-name now gave the guessed record with no thinking.
- v4, the same rule with its reason: forward 5/5.
- v5: no-phone broke (5/5 to 0/5): `"phone": ""` instead of `null`, the shape of the example's phone. first-name 2/5.
- v6: 25/25. The second example (Jo) has the same shape as Priya's email, so first-name may be copying it rather than following a rule.
- v7: no change in score; kept so the rule covers emails unlike Jo's. Costs 42 more input tokens per call.
- Prompt cost: tidy's input grew from 209 to 621 tokens (about 3x), paid on every call.
- Forward email, thinking vs result: v2–v3 (no reason in the rule): 24 runs, 11 with thinking, phone null in all 24. v4–v8 (rule with its reason): 30 runs, 10 with thinking, phone right in all 30. The rule decided the result, not the thinking.

### Effort: medium vs low (v8)
- Rule written before the run: low stays only if no email does worse than at medium.
- Low, run twice: 25/25 both times, 0 thinking tokens, 1635 output tokens both times (16.5 s, 17.9 s). Medium (v7): 25/25, 2312 output tokens, 677 thinking.
- Decision: effort low. 30% fewer output tokens at the same score. The recording found the opposite (forward 0/5 at low), so this holds for this model and these five emails only.

## Day 9: think step by step vs effort

- Question: context budget (2,000 − 312 − 3 × 287 − 296), answer 531, worked out by hand first.
- Script: `uv run python -m warmups.reasoning`, max_tokens=2000, no system prompt. Run on 2026-12-14.
- Right: "531" appears in the reply. Number only: the reply is exactly "531".

| Wording | Effort | Right /5 | Number only /5 | Median out | Median thinking |
|---|---|---|---|---|---|
| plain ("Reply with the number only.") | low | 5 | 0 | 63 | 0 |
| plain ("Reply with the number only.") | high | 5 | 5 | 68 | 65 |
| step by step ("Think step by step.") | low | 5 | 0 | 157 | 0 |
| step by step ("Think step by step.") | high | 5 | 0 | 206 | 65 |

- All 20 replies were right. Neither the wording nor the effort changed the answer.
- Only plain + high gave the bare number. At low effort there was no thinking, and the working went into the reply even when told "number only".
- Step by step + high paid twice: 65 thinking tokens, then the steps written out again (206 out, 3x the plain answer).
- Five runs per row, one question: observations, not rates.

## Day 10: from a requested shape to a schema

- Schema: `Contact` in `warmups/contact.py` (five fields, each `str | None`, no defaults, extra keys forbidden), sent as `output_config.format` on every call.
- Runner: `uv run python -m warmups.run_trials`, 5 runs per trial. Model: claude-haiku-5-5, effort low, run on 2026-12-14.

### The schema, step by step
| Run | Trials | Parsed | Matched | Tokens in (tidy) | Tokens in (empty) | Output tokens | Seconds |
|---|---|---|---|---|---|---|---|
| v8, no schema, + empty email | 6 | 30/30 | 30/30 | 621 | 542 | 1780 | 20.4 |
| v8 + schema | 6 | 30/30 | 30/30 | 1117 | 1038 | 1780 | 34.0 |
| v9: format sentence removed | 6 | 30/30 | 30/30 | 1077 | 998 | 1780 | 40.4 |
| v9 + thread trial | 7 | 35/35 | 35/35 | 1077 | 998 | 3118 | 40.4 |

- Empty email: 5/5 before the schema (five nulls, 29 tokens out). The recording got 0/5 here; on this prompt the request already held.
- First schema call: rejected with 400, "additionalProperties must be explicitly set to false". Fixed with `extra="forbid"`.
- Cost of the schema: +496 input tokens on every call, the same output. Removing the format sentence the schema replaced saved 40.
- Thread: 5/5 Marcus. The only trial that thought at effort low (176–260 thinking tokens per run, all 1083 in that run).

### Taking "nothing" away (plain `str`, then restored)
- 30/30 parsed; first-name, no-phone and empty fell to 0/5 matched.
- no-phone, 3 replies: `"+1 555 0188"` (the phone from the prompt's example, someone else's number), `""`, `"+0"`.
- empty, 3 replies: all `""` twice; once `",null,"` inside every string.
- Every field needs an honest way to say "not there". Without one, the model fills the type, including with copied data.

### Extract: five messy signatures (`uv run python -m warmups.extract`)
- All 5 validated; "no phone" came back with `phone=None`.
- Valid but questionable: Greta's phone `ext. 4417`, Mateo's email `quillcraft,example`, Ingrid's two numbers (mobile in run 1, office in runs 2 and 3, nothing in the prompt says which).
- `check` flags: Greta's phone (4 digits, needs 7) and Mateo's email, in both runs. Logged to `logs/flags.jsonl`. No flag for Ingrid.
- max_tokens=40: stop reason `max_tokens`, and the client raised `NoText: max_tokens` before any parsing. The recording's client passed the cut-off reply on and the validator failed with "EOF while parsing".

### Limits
- Five runs per trial, one model: observations, not rates.
- 35/35 says the trials pass, not that every email will. The thread is a single labelled example.

## Day 11: tool calling, one round trip by hand

- Tool: `lookup_company(domain)` in `warmups/company_tool.py`, reading `warmups/customers.csv` (5 invented companies).
- Question: "Which company does the sender of this email work for?", asked about 3 invented emails.
- Model: claude-haiku-5-5, default effort, max_tokens=1024, run on 2026-12-15.

| Email | What it tests | Should the tool be called? |
|---|---|---|
| marcus | only a domain, and it is in the list | yes |
| priya | only a domain, and it is not in the list | yes |
| farah | the signature names the company | no |

### When is the tool called? (`uv run python -m warmups.tool_trials`, 5 runs per email)
| Description | marcus called | priya called | farah called | Right decisions | Calls | Input tokens | Output tokens | Thinking tokens | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| 1 sentence: what it does | 5/5 | 5/5 | 5/5 | 10/15 | 30 | 15720 | 2482 | 341 | 22.0 |
| 3 sentences: + when to use it, when not to | 5/5 | 5/5 | 0/5 | 15/15 | 25 | 14150 | 2475 | 815 | 20.0 |

- Only the description changed between the two rows: no function, schema or logic.
- The longer description costs 32 more input tokens per call; five calls fewer brought total input down 10%.
- Output stayed level, with more of it thinking: every first call in the second run thought before deciding (31-87 tokens).

### What broke on the way
- Appending only the reply's text before sending the tool result: 400, "each `tool_result` block must have a corresponding `tool_use` block in the previous message". Fixed by appending `resp.content` unchanged.
- Unknown domain (priya): `KeyError` ended the script with the model still waiting. Now the lookup returns `ok: false` with a reason, sent with `is_error`, and the model says it could not determine the company.

### Limits
- Three emails, five runs each, one model: evidence, not proof. Rerun `tool_trials` whenever the description changes.
- `strict: True` was added after these counts; no run so far sent an input that did not fit.

## Day 12: retries, a time budget and the cost of a call

- One small question through `llm/client.py` (`warmups/one_call.py`), model claude-haiku-5-5, run on 2026-12-15.
- Failures came from a local stub server that returns one chosen status and counts requests (`warmups/stub_server.py`), an address that never answers (`http://10.255.255.1`), and a wrong model name.

### How many requests does one call become? (stub answering 529)
| Client | Attempts in my code | Requests the server counted | Waits (s) |
|---|---|---|---|
| No retry code, SDK default | 1 | 3 | not shown |
| My loop, SDK retries still on | 4 | 12 | 1.4, 2.2, 4.4 |
| My loop, `max_retries=0` | 4 | 4 | 1.1, 2.0, 4.1 |

- Two retry layers multiply: 4 attempts x 3 SDK requests = 12.
- 429 with `retry-after: 2`: 4 requests, waits of exactly 2.0, 2.0 and 2.0 s. The server's number replaces the backoff.

### When does it stop?
| Failure | Attempts | What happened |
|---|---|---|
| 404, wrong model name | 1 | raised at once (0.6 s), no retry |
| Address that never answers | 2 of 4 allowed | 20.0 s + 1.4 s wait + 20.0 s, then "no time for another try" |

- Without a total budget, four 20 s attempts plus waits of about 1, 2 and 4 s could take about 87 s. The 45 s budget stopped this one at about 41 s.
- Every failed attempt now has its own log row: attempt, status, error, retrying.

### What does a call cost?
- One short question: 20 tokens in, 48 out = $0.000026. Output is 92% of it.
- Prices used: $0.10 in and $0.50 out per million tokens, for prompts up to 100,000 tokens (checked 2026-12-15).
- Day 11's two tool descriptions, priced:

| Description | Right decisions | Input tokens | Output tokens | Cost |
|---|---|---|---|---|
| 1 sentence | 10/15 | 15720 | 2482 | $0.002813 |
| 3 sentences | 15/15 | 14150 | 2475 | $0.0026525 |

- The longer description cost 6% less, all but a sliver of it from fewer input tokens. The clear win is accuracy, not price.

### Limits
- One run per failure case, and one run per description: the 6% could change on a rerun.
- The price table holds one model and the lower price tier. Other models log `cost_usd: null`; a prompt over 100,000 tokens would be priced too low.
- An attempt that times out has no token counts, so its cost is not known.
