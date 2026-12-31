# Changelog

One entry per tag, newest first. Say what changed and which number it moved,
so a reviewer can see how the system grew. Copy the v0.1 block for each new tag.

## v0.4.1 · 2026-12-31

### Fixed

- `warmups/helpdesk.py`, a colleague's help desk agent with green tests and seven mistakes, one for each day of Week 4. It now checks the stock in code before an order, has room for 10 steps instead of 2, tells Claude the right item names after a wrong one, asks for a yes before it orders (nobody there is a no), starts a new chat for every person, offers only the read-only tools to other apps, and its check counts only answers that contain the right one.
- `tests/test_helpdesk.py`: a test that was red on the program as it came (it ordered without anybody's yes) and is green now.

## v0.4 · 2026-12-31

### Added

- A workflow (Day 22): Claude writes 1–3 searches, my code runs and joins them. Two-part questions 6 vs 2 of 15 against one search.
- An agent (Day 23): Claude decides each next search; at most 10 steps. On-call questions 13 of 15, where one search and the workflow got 0.
- `on_call_today` (Day 24): a live tool with a card written for Claude, only with `--team`. 3 to 14 of 15 right.
- A trace, limits and a yes (Day 25): every step in logs/trace.jsonl; 10 steps, 1 cent, 30 s, with a last word; `send_message` only after my `y`.
- A memory (Day 26): `--chat`, the chat as a source called "our chat", summaries after 8 messages. My summary prompt: 15 to 30 of 30.
- An MCP server (Day 27): other AI apps use my search; each result starts with its page's address; team pages only with `--team`, no `send_message`. A stranger app named the right page 0 then 9 of 10.
- Routing (Day 28): `choose.py` picks the workflow or the agent with one small call to Claude; `--search`, `--workflow`, `--agent` still pick it by hand. 16 of 16 people and 16 of 16 others on new questions, against 2 and 10 with two keywords.
- Tests: 175, none calls Claude except the 6 from v0.2.

## v0.3.2 · 2026-12-27

### Added

- `sourcebook/search.py`: `search(question)` gives the 5 chunks the answer program sends the model, best first, each with its page and text. `uv run python -m sourcebook.search "question"` lists them, and `--text` prints their words too. It's the old `find()` from `sourcebook/__main__.py`, which now imports it.
- `tests/test_search.py`: 2 tests, no store and no model needed.

## v0.3.1 · 2026-12-27

### Fixed

- `warmups/handbook.py`, a colleague's handbook app whose two tests were green, had seven mistakes, one for each idea of Week 3. Fixed: it cuts pages at headings with the title in front, keeps the nearest chunks whatever their similarity, tells the model to answer only from the documents, reads the pages again on every run so a changed page is followed, merges the two searches by place instead of adding scores, turns citations on and shows no answer without a source, and its check counts only the 3 chunks the model gets (it counted 30, in a handbook of 23).
- `tests/test_handbook.py`: 6 new tests, red on the program as it came and green after the fixes. The score-adding fix is checked by reading, because the pretend model can't tell the two apart.

## v0.3 · 2026-12-27

### Added

- `sourcebook/parse.py`, `chunk.py`, `embed.py`: Kubernetes pages to clean text, cut on headings into chunks of at most 180 words with 30 of overlap, embedded locally with BAAI/bge-small-en-v1.5.
- `sourcebook/ingest.py`: a Chroma store in `data/index/chroma`, one record per chunk with its vector, text and five facts (doc_id, title, section, source, acl). Stable IDs, upsert, and stale IDs deleted, so two runs in a row give the same store.
- `sourcebook/retrieve.py`: search by meaning (`dense`), by words (`keyword`, BM25 with a tokenizer that keeps codes whole), and both fused by reciprocal rank (`hybrid`).
- `sourcebook/__main__.py`: `uv run python -m sourcebook "question"`. The top 5 fused chunks go to the model as documents with citations on (`ask_with_sources` in `llm/client.py`). Every cited part gets a number, with the page's address and the exact words under the answer. No cited part, no answer: "I can't find that in the docs."
- `groundtruth/`: a baseline (the one page sharing the most words with the question), 30 questions with their right pages, and `retrieval.py`, which counts the hit rate of every search and compares them with a sign test.
- Tests: 40 in total, all without a model call except the 6 from v0.2.

### Measured

- Right page among what the model gets, 30 questions about the pods folder: baseline 11, words 25, meaning 22, both (depth 10) 25, both at depth 50 24.
- Sign test on the questions where two searches disagree: both against the baseline 14 to 0 (a coin: less than 1 in 100, real); against meaning 3 to 0 (25 in 100, could be chance); against words 1 to 1; depth 10 against 50, 2 to 1 (no difference shown).
- An answer with sources: about 3,600 tokens in, $0.00056. "Who wrote the first version of Linux?" got 141 tokens from the model, none cited, so none shown.
- 17 synthetic questions for $0.006.

### Known issues

- The store holds only the pods folder (17 of 1,792 pages). The whole corpus needs batches (5,461 records per call).
- All four questions every search lost use everyday words the pages don't: "debugging container" (ephemeral container), "slow app while starting up" (startup probe), "last one evicted" (Guaranteed class), "only on certain machines" (node selection).
- 14 of the 30 questions were written by Claude after seeing the search's results, so they may be easier for it than a stranger's questions.
- The acl fact is stored but search doesn't filter on it.

## v0.2 · 2026-12-17

### Added

- `warmups/extract.py`: a command. One email in, from a file or standard input; one validated contact record out on standard output, as JSON; status lines on standard error. Exit status 1 when no record is finished.
- `prompts/extractor.yaml`: the extractor's prompt in one versioned file, now v11, holding the system prompt, the tool description and the email tags.
- `warmups/contact.py`: the `Contact` schema sent as structured output, with a validator that drops a phone of fewer than 7 digits.
- `warmups/company_tool.py`: `lookup_company`, called by the model through a tool loop capped at 3 rounds. Every log row records `tools_called`.
- `llm/client.py`: its own retry loop (408, 409, 429, 5xx and timeouts, with backoff, jitter and `retry-after`), SDK retries off, one 45-second budget per call, `cost_usd` in every row, and a row for every failed attempt.
- `warmups/accuracy.py` and `warmups/labels.jsonl`: field-level accuracy against 20 emails in `samples/`, each labeled by hand before any run.
- Tests: 2 for the validator and 3 for the scoring, which run without a key; 6 that call the model and skip without one.
- `data/`: the corpus, 1,792 Markdown pages of the Kubernetes docs (CC BY 4.0), with its source, license and size in `data/README.md`.

### Measured

- Accuracy over 20 labeled emails (n = 20, one email is 5 points): first run name 19, title 19, company 19, email 20, phone 19; after fixes (prompt v11) 20/20 on every field.
- One scoring run: 22 calls, about $0.0045.
- Retries: one question was 12 requests to a failing server (4 attempts x 3 SDK retries); with `max_retries=0`, 4.
- Time budget: an address that never answers stopped after 2 attempts, about 41 s, inside the 45 s budget.
- Tool loop: an email that names its company is 1 call, about $0.00018; one with only a domain is 2 calls, about $0.00044.
- Tool description: one sentence, 10/15 right decisions to call or not; three sentences with "when not to", 15/15.
- Schema as structured output: +496 input tokens per call.

### Known issues

- The fixes were made against the same 20 emails they are scored on, so 20/20 is a best case, and n = 20 can't tell 95% from 100%.
- Six tests and the scoring script call the real model, so GitHub skips the tests and never runs the script.
- Nothing reads the corpus yet. 543 of the 1,792 pages have a heading that is a template tag from the website's build, not a real heading.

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
