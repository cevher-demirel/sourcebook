# Learning log

One entry per week, written before you tag. Keep it short and specific: it
feeds your Day 43 README and the stories you tell in interviews.

- **What I built:** what runs now that didn't last week.
- **One decision + evidence:** the options, your choice, and the number or
  observation behind it.
- **One thing that broke:** what failed, how you found it, and the fix (or why
  it's still open).

Notes the days ask for, such as the Day 2 token table or the Day 4 sentences
on attention, go under that week's three lines.

## Week 1 · v0.1 · How LLMs work, and your first call

### Day 1

**What I built:**

A cloned sourcebook repo running locally with uv: `uv sync` installed the dependencies, `uv run pytest -q` passed 11 tests, and `uv run ruff check .` passed, with `.env` kept out of git.

**Decision + evidence:**

I cloned the course template instead of starting from `uv init`. The starter's 11 passing tests and clean lint showed the project was set up correctly.

**What broke:**

`uv init` created a `src/` package layout, so `uv run main.py` failed with "program not found". I fixed it by adding a plain `main.py` and simplifying `pyproject.toml`.

### Day 2

**Tokens:**

Measured one English paragraph with the OpenAI tokenizer: 429 characters, 91 tokens, about 4.7 characters per token.

**Decision + evidence:**

I measured the paragraph instead of relying on the "about 4 characters per token" rule. The result, 4.7, was a little higher, because common words like "morning" and "notebook" are single tokens.

**What broke:**

My estimate of the paragraph's length (390 characters) was wrong. The tokenizer counted 429, so I now measure instead of guessing.

### Day 3

**How models are built:**

Models learn from large collections of internet text, books and code. At each step, a model predicts the probabilities of the next token and picks one at random, which is why the same prompt can give different answers.

**Why models are confidently wrong:**

A model predicts likely text rather than checking facts, and it has no built-in way to know when it's wrong. The fixes are grounding (answering from supplied sources), abstaining (saying "I don't know") and evals (measuring accuracy on questions with known answers).

**ML vs AI engineering:**

ML engineers train models, including neural networks, to reduce loss. AI engineers build products on top of pretrained models, using prompts, retrieval and tests.

### Day 4

**How a transformer works:**

Each token starts as a vector (an embedding) that represents its meaning. 
Attention lets each token look at the other tokens and decide which ones matter for it. 
Transformer layers update those vectors, using parameters that training has tuned. 
The model then predicts the next token, appends it to the text, and repeats the process. 
Every new token reruns over all the text so far, so cost and wait grow with length.

### Day 5

**Sampling settings:**

Temperature controls how random the next-token choice is: higher is more varied, lower is more predictable. Top-p limits the choices to the most likely tokens whose probabilities add up to p.

**Why settings differ:**

Many reasoning models don't accept temperature or top-p, because they're built to make controlled choices that aim for a good result. Instead, they offer a reasoning-effort control, which sets how much the model thinks before it answers. Even at temperature 0, output isn't fully reproducible, because the servers and hardware can do the same math slightly differently from run to run.

**Cost and latency:**

Both scale with tokens. Each request is billed for the input it reads and the output it writes, and the response takes longer as either grows.

**Models compared:**

- Small, fast model: Claude Haiku 5.5 (`claude-haiku-5-5`). Context window 1M tokens (1,000,000), maximum output 128K tokens (128,000). Controls: adaptive thinking and default effort medium. Fastest, from $0.10 input and $0.50 output per million tokens.
- 
Larger model: Claude Sonnet 5.5 (`claude-sonnet-5-5`). Context window 1M tokens (1,000,000), maximum output 128K tokens (128,000). Controls: adaptive thinking and default effort high. Fast, $2 input and $10 output per million tokens.

Both have the same context window and max output, so the difference is speed, price and default effort.

## Week 2 · v0.2 · Prompts, schemas and tools

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 3 · v0.3 · RAG

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 4 · v0.4 · Agents

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 5 · v0.5 · Evaluation and ops

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 6 · v0.6 · Safety, ML and the ship gate

**What I built:**

**One decision + evidence:**

**One thing that broke:**
