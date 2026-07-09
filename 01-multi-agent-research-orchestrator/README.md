# 01 — Multi-Agent Research Orchestrator

A **Manager agent** splits a broad topic into 3 subtopics, spins up 3 **Researcher
agents** in parallel (each with its own tool-use loop), then a final Manager call
synthesizes their findings into one report.

## Run it

```bash
pip install anthropic
export ANTHROPIC_API_KEY="your-key"
python orchestrator.py "the future of renewable energy storage"
```

## What this demonstrates

| Concept | Where in the code |
|---|---|
| Forced tool use for structured output | `get_manager_subtopics()` — `tool_choice={"type": "tool", ...}` |
| Single-agent tool-use loop (call → execute → return result) | `run_researcher()` |
| Multi-agent orchestration / Swarm pattern | `main()` — `ThreadPoolExecutor` running 3 researchers concurrently |
| Local execution of tool calls (the model never executes anything itself) | `mock_web_search()` is called by *our* code, not Claude |
| Cost visibility | Token usage printed per researcher and summed |

## Why this satisfies "multi-agent orchestration"

This isn't a single prompt pretending to be multiple agents — it's genuinely
3 separate API conversations running concurrently, each with its own message
history and tool loop, coordinated by a Manager that never sees the raw research
data, only the summarized findings. That separation of concerns (Manager reasons
about structure, Workers reason about content) is the core idea behind the
Swarm / multi-agent orchestration pattern referenced in Q96.

## Talking points if asked to defend this

- **"Why not one big prompt?"** — Splitting into parallel agents cuts wall-clock time
  (3 researches run concurrently instead of sequentially) and keeps each agent's
  context small and focused, which improves accuracy per Q10's "recency bias" and
  Q51's "tool/context overload" findings.
- **"How do you handle a researcher failing?"** — Right now failures propagate via
  `fut.result()` raising; a production version would wrap each researcher call in
  the retry logic from App 03.
- **"How would you extend this?"** — Add a `route_to_specialist` tool on the Manager
  (Q57's Router pattern) so subtopics get sent to differently-specialized worker
  prompts instead of identical ones.
