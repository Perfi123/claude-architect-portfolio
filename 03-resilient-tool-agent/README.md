# 03 — Resilient Tool-Calling Agent

An agent with 3 tools — one reliable (`get_weather`), one intentionally flaky
(`flaky_api`, fails ~40% of the time), and one destructive (`delete_account`,
requires human approval). Demonstrates the reliability patterns that separate a
working demo from something safe to actually deploy.

## Run it

```bash
pip install anthropic
export ANTHROPIC_API_KEY="your-key"
python resilient_agent.py
```

Scenario 3 will pause and prompt you in the terminal for approval before
"deleting" the mock account — that pause is the point, not a bug.

## What this demonstrates

| Concept | Where in the code |
|---|---|
| API-level retry with exponential backoff + jitter (429/529) | `call_claude_with_retry()` |
| Tool-level error surfacing via `is_error` | `execute_tool_with_hitl()` returns `(text, is_error)`, fed into `tool_result` |
| Hard iteration cap to prevent infinite loops | `MAX_ITERATIONS` in `run_agent()` |
| Human-in-the-loop for destructive actions | `DESTRUCTIVE_TOOLS` set + `input()` approval gate |
| Never trusting the model to self-execute | All `TOOL_IMPLEMENTATIONS` calls happen in *our* process, never Claude's |

## Why this satisfies "reliability patterns"

Reliability isn't a slide bullet here — it's forced to actually trigger. The
flaky tool fails often enough that a real run will show Claude receiving an
`is_error: true` result and adjusting its next move, and the destructive tool
will not execute without a real keystroke of approval. That's a meaningfully
different claim than "I know retries and HITL are best practices."

## Talking points if asked to defend this

- **"What's the difference between the two retry mechanisms?"** — API-level
  retries (`call_claude_with_retry`) handle transport/rate-limit failures where
  Claude never even produced a response. Tool-level errors (`is_error`) handle
  cases where Claude *did* respond and asked for a tool, but the tool itself
  failed — Claude needs to see that failure to decide what to do next.
- **"Why cap iterations instead of trusting Claude to stop on its own?"** — Q91
  is explicit that infinite loops from repeated tool failures are a known failure
  mode; a hard cap is a cheap, deterministic safety net regardless of how well
  the model is expected to behave.
- **"Is `input()` realistic for production HITL?"** — No — it's a stand-in for a
  real approval flow (Slack button, admin dashboard, queued ticket). The
  architectural point is *where* the pause happens (before execution, not after),
  which transfers directly to a production implementation.
