# 02 — Context-Cached Document Q&A

Answers repeated questions against a static employee handbook using **prompt
caching**, and demonstrates a **sliding-window + summarization** strategy so the
conversation doesn't grow unbounded.

## Run it

```bash
pip install anthropic
export ANTHROPIC_API_KEY="your-key"
python doc_qa.py
```

Watch the `[usage]` line after each answer — the first call shows `cache_write`
tokens, subsequent calls (within the ~5 minute TTL) shift to `cache_read` tokens,
which are billed at a steep discount versus reprocessing the handbook every time.

## What this demonstrates

| Concept | Where in the code |
|---|---|
| `cache_control: {"type": "ephemeral"}` on static content | `build_system_block()` |
| Never caching dynamic content (anti-pattern) | Running summary is deliberately placed *outside* the cached block |
| Cache write vs. cache read visibility | `ask()` prints both metrics every call |
| Sliding window eviction + summarization | `main()` — once `len(history)` exceeds the threshold, oldest turns are summarized and dropped |
| Cheap model for a cheap task | Summarization uses `CLAUDE_FAST_MODEL`, not the main model |

## Why this satisfies "context management + cost optimization"

This isn't a description of caching — it's a program that measurably shows the
cache-write-then-cache-read transition across real API calls, and a context
window that would otherwise grow linearly being kept flat via periodic
compression. Both are named, specific patterns from the exam blueprint (Q61-Q65
for caching mechanics, Q69/Q78 for the sliding-window pattern), not general LLM
trivia.

## Talking points if asked to defend this

- **"Why not cache the summary too?"** — The summary changes every few turns, so
  caching it would mean paying cache-write costs repeatedly for something that's
  rarely re-read from cache before it changes again (Q77's anti-pattern).
- **"What's the actual dollar savings?"** — Run the script twice in a row within 5
  minutes and compare `cache_read_input_tokens` on the second run's first call —
  that's the input-token volume you're no longer paying full price for.
- **"Why summarize instead of just truncating?"** — Pure truncation silently loses
  facts the user may reference later ("what did you say about PTO rollover?").
  Summarization keeps a compressed but present record.
