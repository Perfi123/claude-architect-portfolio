# Claude Certified Architect — Portfolio Projects

This repo contains **4 small, self-contained applications** built to demonstrate the
"Build for Real" week of CCA-F prep: multi-agent orchestration, context management,
cost optimization, and reliability patterns — the same domains that make up the
majority of the exam blueprint (Agentic Design 27%, Claude Code 20%, Prompt
Engineering 20%, Tool/MCP 18%, Context Mgmt 15%).

Each app is deliberately small (one file, <250 lines) so it's easy to read end-to-end,
but each one implements a *real* architectural pattern you'd defend in an interview —
not a toy demo. Every README links the pattern back to specific scenario questions
from the 100-question study guide, so you can point to working code as evidence.

## Apps at a glance

| # | App | Primary pattern | Exam domain(s) | Maps to Q# |
|---|-----|------------------|-----------------|------------|
| 01 | [Multi-Agent Research Orchestrator](./01-multi-agent-research-orchestrator) | Manager → parallel Worker agents (Swarm) | Agentic Design & Orchestration | Q44, Q56, Q57, Q96 |
| 02 | [Context-Cached Document Q&A](./02-context-cache-document-qa) | Prompt caching + sliding-window context | Context Management & Cost Optimization | Q61–Q65, Q69, Q76, Q77 |
| 03 | [Resilient Tool-Calling Agent](./03-resilient-tool-agent) | Retries, error recovery, HITL, iteration limits | Tool Use & Reliability | Q41, Q45, Q46, Q51, Q59, Q60, Q90, Q91, Q95 |
| 04 | [Evaluator-Optimizer Pipeline](./04-evaluator-optimizer-pipeline) | Cheap-model critique loop | Cost Optimization & Agentic Workflows | Q71, Q80, Q92 |

## How to talk about this in the demo

If someone asks "how did you satisfy the Week 3 build requirement," the honest answer is:

> "I built four small applications, each isolating one architectural pattern from the
> exam blueprint rather than one big app that vaguely touches everything. That let me
> stress-test each pattern individually — for example, forcing tool errors to verify my
> retry logic actually works, or measuring token counts before/after enabling prompt
> caching to see the real cost delta."

Then hand them the GitHub link. Each app's README has a "Why this satisfies X" section
you can paraphrase on the spot.

## Setup (applies to all 4 apps)

```bash
python3 -m venv venv
source venv/bin/activate
pip install anthropic

export ANTHROPIC_API_KEY="your-key-here"
```

Each app folder has its own `requirements.txt` and can be run independently:

```bash
cd 01-multi-agent-research-orchestrator
python orchestrator.py
```

## Design principles used across all 4 apps

These are called out explicitly in code comments, matching Q100's "ultimate principle":

- **Never trust the model blindly** — every tool call is validated before execution
- **System prompt vs. messages array** — instructions and data are never mixed (Q5, Q31)
- **Stateless model, stateful backend** — every app manages its own conversation history (Q37)
- **Explicit error handling** — `is_error` tool results, exponential backoff, hard iteration caps
- **Cost visibility** — every app prints token usage (`input_tokens`, `output_tokens`,
  and cache metrics where relevant) so cost tradeoffs are never invisible

## Not included (by design)

These apps intentionally skip production concerns (auth, persistence, deployment
configs, test suites) to stay readable in one sitting. If asked, be upfront that
these are architecture demonstrations, not production-hardened services — that's a
more credible answer than overclaiming.
