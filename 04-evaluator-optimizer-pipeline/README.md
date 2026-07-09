# 04 — Evaluator-Optimizer Pipeline

A drafter (expensive model) writes a product announcement; an evaluator (cheap
model) grades it against an explicit rubric via forced tool use; the loop repeats
with feedback until it passes or hits a max-iteration cap.

## Run it

```bash
pip install anthropic
export ANTHROPIC_API_KEY="your-key"
python pipeline.py
```

## What this demonstrates

| Concept | Where in the code |
|---|---|
| Evaluator-Optimizer workflow | `run_pipeline()` — draft → evaluate → revise loop |
| Structured grading via forced tool use | `evaluate()` — `tool_choice={"type": "tool", ...}` guarantees a parseable `passes`/`issues` result, no regex-parsing free text |
| Cheap model for a narrower task | `EVALUATOR_MODEL` defaults to the fast/cheap model, `DRAFTER_MODEL` to the stronger one |
| Iteration cap with human escalation | `for...else` — after `MAX_ITERATIONS`, the loop reports failure instead of looping forever |
| Per-model cost visibility | Final "Cost breakdown" section sums tokens separately per model |

## Why this satisfies "cost optimization"

The point isn't just "use a cheaper model somewhere" — it's routing the *specific
subtask* (rubric grading against explicit criteria) to the model tier that's
actually sufficient for it, while keeping the subtask that benefits from stronger
reasoning (creative drafting) on the stronger model. The cost breakdown at the
end makes that split visible in real tokens, not just as a design claim.

## Talking points if asked to defend this

- **"Why not just use the strong model for grading too?"** — You could, but
  grading against an explicit, enumerated rubric is close to the "classification/
  routing" task Q71 flags as ideal for the cheap model — the marginal accuracy
  gain from the expensive model rarely justifies the cost delta for this specific
  subtask.
- **"What if the evaluator itself is wrong?"** — This is a real risk with
  LLM-as-judge setups; a production version would periodically sample evaluator
  decisions for human spot-checks (related to Q89's LLM-as-Judge pattern) rather
  than trusting it unconditionally forever.
- **"Why forced tool use for the evaluator instead of asking for JSON in the
  prompt?"** — Forced tool use with a JSON Schema guarantees structure (Q43);
  asking nicely for JSON in free text is more prone to formatting drift over many
  iterations.
