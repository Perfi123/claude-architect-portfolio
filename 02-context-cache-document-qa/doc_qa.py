"""
Context-Cached Document Q&A
=============================
Pattern: Prompt Caching (Q61-Q65) + sliding-window context with summarization (Q69).

Two things are demonstrated back to back:

PART A — Prompt Caching
A static 1000+ token document is marked with cache_control: {"type": "ephemeral"}.
The first call pays full price to *write* the cache (cache_creation_input_tokens).
Every call after that, within the 5-minute TTL, reads from the cache at a steep
discount (cache_read_input_tokens) instead of reprocessing the whole document.
We print both numbers after every call so the savings are visible, not theoretical.

PART B — Sliding Window + Summarization
Once the conversation exceeds a turn threshold, older turns are compressed into
a single summary message instead of being evicted outright or left to grow
unbounded. This keeps latency/cost roughly flat as the conversation grows,
instead of increasing linearly with turn count (Q69, Q78).

Run:
    python doc_qa.py
"""

import os
import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
SUMMARY_MODEL = os.environ.get("CLAUDE_FAST_MODEL", "claude-haiku-4-5-20251001")

# Keep the window small on purpose so the demo actually triggers summarization
# without needing dozens of turns. In production this would be much higher.
MAX_TURNS_BEFORE_SUMMARY = 4

client = anthropic.Anthropic()

with open(os.path.join(os.path.dirname(__file__), "employee_handbook.txt")) as f:
    HANDBOOK_TEXT = f.read()


def build_system_block(running_summary: str | None):
    """
    The static handbook is cached. The running summary (if any) is dynamic and
    therefore NOT cached — caching dynamic content wastes cache-write overhead
    for something that will never be re-read from cache (Q77's anti-pattern).
    """
    blocks = [
        {
            "type": "text",
            "text": HANDBOOK_TEXT,
            "cache_control": {"type": "ephemeral"},
        }
    ]
    if running_summary:
        blocks.append(
            {
                "type": "text",
                "text": f"\n\nSUMMARY OF EARLIER CONVERSATION:\n{running_summary}",
            }
        )
    return blocks


def summarize_history(messages: list[dict]) -> str:
    """Compress older turns into a dense paragraph using the cheap/fast model (Q71)."""
    transcript = "\n".join(
        f"{m['role'].upper()}: {m['content']}"
        for m in messages
        if isinstance(m["content"], str)
    )
    resp = client.messages.create(
        model=SUMMARY_MODEL,
        max_tokens=300,
        messages=[
            {
                "role": "user",
                "content": f"Summarize the key facts and conclusions from this Q&A "
                           f"transcript in 3-4 dense sentences:\n\n{transcript}",
            }
        ],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def ask(question: str, history: list[dict], running_summary: str | None):
    system_blocks = build_system_block(running_summary)
    messages = history + [{"role": "user", "content": question}]

    resp = client.messages.create(
        model=MODEL,
        max_tokens=400,
        system=system_blocks,
        messages=messages,
    )
    answer = "".join(b.text for b in resp.content if b.type == "text")

    usage = resp.usage
    cache_created = getattr(usage, "cache_creation_input_tokens", 0) or 0
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    print(f"    [usage] input={usage.input_tokens} output={usage.output_tokens} "
          f"cache_write={cache_created} cache_read={cache_read}")

    return answer


def main():
    history: list[dict] = []
    running_summary = None

    questions = [
        "How many days per week can employees work remotely?",
        "What's the home office stipend and how long do I have to submit receipts?",
        "How much PTO do I get after 2 years, and does it roll over?",
        "What's the meal reimbursement limit for international travel?",
        "How many weeks of parental leave do birthing parents get?",
        "Does parental leave run alongside or in addition to FMLA?",
    ]

    for i, q in enumerate(questions, 1):
        print(f"\nQ{i}: {q}")
        answer = ask(q, history, running_summary)
        print(f"A{i}: {answer.strip()}")

        history.append({"role": "user", "content": q})
        history.append({"role": "assistant", "content": answer})

        # Sliding window: once history grows past the threshold, compress the
        # oldest turns into a running summary and drop them from `history`.
        if len(history) > MAX_TURNS_BEFORE_SUMMARY * 2:
            print("    [context mgmt] window exceeded — summarizing older turns...")
            oldest, history[:] = history[:4], history[4:]
            new_summary = summarize_history(oldest)
            running_summary = (
                f"{running_summary}\n{new_summary}" if running_summary else new_summary
            )

    print("\n" + "=" * 70)
    print("First call pays full price to WRITE the cache (cache_write > 0).")
    print("Every later call within ~5 minutes should show cache_read > 0 instead")
    print("of a large input_tokens number, since the handbook itself is cached.")
    print("=" * 70)


if __name__ == "__main__":
    main()
