"""
Evaluator-Optimizer Pipeline
==============================
Pattern: one model drafts, a second (cheaper) model critiques, the loop repeats
until the critique passes or a max-iteration cap is hit (Q80, Q92).

Cost angle: the Optimizer (drafting/revising) runs on the expensive model because
writing quality benefits from stronger reasoning. The Evaluator (grading against a
rubric) runs on the cheap/fast model, because grading against explicit criteria is
a simpler task that doesn't need the expensive model's full capability (Q71's
"use Haiku for classification/routing" principle, generalized to grading).

Run:
    python pipeline.py
"""

import os
import anthropic

DRAFTER_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
EVALUATOR_MODEL = os.environ.get("CLAUDE_FAST_MODEL", "claude-haiku-4-5-20251001")
MAX_ITERATIONS = 3

client = anthropic.Anthropic()

EVAL_TOOL = {
    "name": "submit_evaluation",
    "description": "Submit a structured evaluation of a piece of writing against a rubric.",
    "input_schema": {
        "type": "object",
        "properties": {
            "passes": {"type": "boolean", "description": "True if the draft meets all rubric criteria."},
            "issues": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Specific, actionable issues found. Empty if passes=true.",
            },
        },
        "required": ["passes", "issues"],
    },
}


def draft(brief: str, previous_draft: str | None, feedback: list[str] | None) -> tuple[str, dict]:
    """Optimizer step — expensive model, does the actual writing/revising."""
    if previous_draft is None:
        prompt = f"Write a short product announcement (under 120 words) based on this brief:\n{brief}"
    else:
        issues_block = "\n".join(f"- {i}" for i in feedback)
        prompt = (
            f"Revise this draft to fix the issues below. Keep it under 120 words.\n\n"
            f"DRAFT:\n{previous_draft}\n\nISSUES TO FIX:\n{issues_block}"
        )

    resp = client.messages.create(
        model=DRAFTER_MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    usage = {"model": DRAFTER_MODEL, "input": resp.usage.input_tokens, "output": resp.usage.output_tokens}
    return text, usage


def evaluate(brief: str, draft_text: str) -> tuple[dict, dict]:
    """Evaluator step — cheap model, grades against an explicit rubric via forced tool use."""
    rubric = (
        "Rubric:\n"
        "1. Under 120 words\n"
        "2. Mentions the product name explicitly\n"
        "3. Has a clear call-to-action\n"
        "4. No unexplained jargon or acronyms\n"
        "5. Professional but energetic tone"
    )
    resp = client.messages.create(
        model=EVALUATOR_MODEL,
        max_tokens=400,
        tools=[EVAL_TOOL],
        tool_choice={"type": "tool", "name": "submit_evaluation"},
        messages=[
            {
                "role": "user",
                "content": f"Brief:\n{brief}\n\n{rubric}\n\nDraft to evaluate:\n{draft_text}",
            }
        ],
    )
    for block in resp.content:
        if block.type == "tool_use" and block.name == "submit_evaluation":
            usage = {"model": EVALUATOR_MODEL, "input": resp.usage.input_tokens, "output": resp.usage.output_tokens}
            return block.input, usage
    raise RuntimeError("Evaluator did not return the expected tool call.")


def run_pipeline(brief: str):
    current_draft = None
    feedback = None
    all_usage = []

    for iteration in range(1, MAX_ITERATIONS + 1):
        print(f"\n--- Iteration {iteration} ---")
        current_draft, draft_usage = draft(brief, current_draft, feedback)
        all_usage.append(draft_usage)
        print(f"[draft ({DRAFTER_MODEL})]:\n{current_draft}")

        evaluation, eval_usage = evaluate(brief, current_draft)
        all_usage.append(eval_usage)
        print(f"[evaluation ({EVALUATOR_MODEL})]: passes={evaluation['passes']} "
              f"issues={evaluation['issues']}")

        if evaluation["passes"]:
            print(f"\n✅ Passed after {iteration} iteration(s).")
            break
        feedback = evaluation["issues"]
    else:
        print(f"\n⚠️  Did not pass after {MAX_ITERATIONS} iterations — "
              f"escalate to a human editor rather than looping indefinitely.")

    print("\n=== Final draft ===")
    print(current_draft)

    print("\n=== Cost breakdown ===")
    drafter_input = sum(u["input"] for u in all_usage if u["model"] == DRAFTER_MODEL)
    drafter_output = sum(u["output"] for u in all_usage if u["model"] == DRAFTER_MODEL)
    eval_input = sum(u["input"] for u in all_usage if u["model"] == EVALUATOR_MODEL)
    eval_output = sum(u["output"] for u in all_usage if u["model"] == EVALUATOR_MODEL)
    print(f"Drafter ({DRAFTER_MODEL}):   {drafter_input} in / {drafter_output} out")
    print(f"Evaluator ({EVALUATOR_MODEL}): {eval_input} in / {eval_output} out")
    print("Evaluator tokens are cheap-model tokens — running the same grading "
          "loop entirely on the drafter model would cost meaningfully more per "
          "iteration for a task (rubric grading) that doesn't need the extra capability.")


if __name__ == "__main__":
    run_pipeline(
        "Announce 'Acme Sync', a new feature that lets users automatically sync "
        "their calendar across all connected devices in real time. Target audience: "
        "existing Acme customers via email newsletter."
    )
