"""
Multi-Agent Research Orchestrator
==================================
Pattern: Manager agent -> N parallel Worker (Researcher) agents -> Compiler step.
This is the "Swarm" / Multi-Agent Orchestration pattern (see study guide Q96),
built on top of the Sequential Tool Use pattern (Q56) at the single-agent level
and parallel execution at the orchestration level.

Architecture
------------
                     ┌───────────────┐
                     │  Manager Agent │  <- decides subtopics via forced tool call
                     └───────┬────────┘
                             │ delegate_subtopics(topics=[...])
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        ┌───────────┐  ┌───────────┐  ┌───────────┐
        │Researcher │  │Researcher │  │Researcher │   <- run concurrently
        │  Agent 1  │  │  Agent 2  │  │  Agent 3  │      (ThreadPoolExecutor)
        └─────┬─────┘  └─────┬─────┘  └─────┬─────┘
              └──────────────┼──────────────┘
                             ▼
                     ┌───────────────┐
                     │ Compiler step  │  <- Manager synthesizes final report
                     └───────────────┘

Why a Manager forces a tool call instead of parsing free text:
Free-text subtopic lists are brittle to parse. Forcing `tool_choice` to a specific
tool guarantees a JSON Schema-validated list every time (see Q43).

Run:
    python orchestrator.py "the future of renewable energy storage"
"""

import os
import sys
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

import anthropic

MANAGER_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
RESEARCHER_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")

import os

client = anthropic.Anthropic(
    api_key="dummy",
    base_url=os.environ["PORTKEY_BASE_URL"],
    default_headers={
        "x-portkey-api-key": os.environ["PORTKEY_API_KEY"],
        "x-portkey-provider": "anthropic"
    }
)

# ---------------------------------------------------------------------------
# Mock "web_search" tool. In production this would call a real search API.
# Keeping it mocked means the demo is deterministic and free to re-run.
# ---------------------------------------------------------------------------
def mock_web_search(query: str) -> str:
    return (
        f"[MOCK SEARCH RESULTS for '{query}']\n"
        f"- Finding 1: Relevant developments in {query} as of recent research.\n"
        f"- Finding 2: Key industry players and their approaches to {query}.\n"
        f"- Finding 3: Open challenges and unresolved questions in {query}.\n"
    )


DELEGATE_TOOL = {
    "name": "delegate_subtopics",
    "description": "Split a broad research topic into 3 focused, non-overlapping subtopics for parallel research.",
    "input_schema": {
        "type": "object",
        "properties": {
            "subtopics": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Exactly 3 distinct subtopics that together cover the main topic.",
            }
        },
        "required": ["subtopics"],
    },
}

SEARCH_TOOL = {
    "name": "web_search",
    "description": "Search the web for information on a specific query. Returns a short list of findings.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "The search query."}},
        "required": ["query"],
    },
}


def get_manager_subtopics(topic: str) -> list[str]:
    """Manager agent: forced tool use guarantees structured, parseable output (Q43)."""
    resp = client.messages.create(
        model=MANAGER_MODEL,
        max_tokens=512,
        system="You are a research manager. Break the user's topic into exactly 3 "
               "focused, non-overlapping subtopics suitable for parallel research.",
        tools=[DELEGATE_TOOL],
        tool_choice={"type": "tool", "name": "delegate_subtopics"},
        messages=[{"role": "user", "content": topic}],
    )
    for block in resp.content:
        if block.type == "tool_use" and block.name == "delegate_subtopics":
            return block.input["subtopics"]
    raise RuntimeError("Manager did not return the expected tool call.")


def run_researcher(subtopic: str) -> dict:
    """
    Worker agent: implements the single-agent tool-use loop (Q41).
    1. Ask Claude to research the subtopic (it will call web_search)
    2. Execute the tool locally, return tool_result
    3. Ask Claude to summarize findings into 2-3 sentences
    """
    messages = [
        {
            "role": "user",
            "content": f"Research this subtopic and produce a 2-3 sentence summary "
                       f"of the key findings: {subtopic}",
        }
    ]

    # Turn 1: let Claude decide to call the tool
    resp = client.messages.create(
        model=RESEARCHER_MODEL,
        max_tokens=1024,
        tools=[SEARCH_TOOL],
        tool_choice={"type": "auto"},
        messages=messages,
    )
    messages.append({"role": "assistant", "content": resp.content})

    # Execute any tool_use blocks locally (this is the app's responsibility, not Claude's — Q60)
    tool_results = []
    for block in resp.content:
        if block.type == "tool_use" and block.name == "web_search":
            result_text = mock_web_search(block.input["query"])
            tool_results.append(
                {"type": "tool_result", "tool_use_id": block.id, "content": result_text}
            )

    if tool_results:
        messages.append({"role": "user", "content": tool_results})
        # Turn 2: Claude summarizes with the search results in context
        resp = client.messages.create(
            model=RESEARCHER_MODEL,
            max_tokens=512,
            messages=messages,
        )

    summary = "".join(b.text for b in resp.content if b.type == "text")
    usage = resp.usage
    return {
        "subtopic": subtopic,
        "summary": summary,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
    }


def compile_report(topic: str, findings: list[dict]) -> str:
    """Manager agent, second job: synthesize worker outputs into one report."""
    findings_block = "\n\n".join(
        f"### {f['subtopic']}\n{f['summary']}" for f in findings
    )
    resp = client.messages.create(
        model=MANAGER_MODEL,
        max_tokens=1024,
        system="You are a research manager. Synthesize the researcher findings below "
               "into one cohesive report with a short executive summary.",
        messages=[
            {
                "role": "user",
                "content": f"Topic: {topic}\n\nResearcher findings:\n{findings_block}",
            }
        ],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else "the future of renewable energy storage"
    print(f"\n=== Manager: delegating '{topic}' into subtopics ===")
    subtopics = get_manager_subtopics(topic)
    for i, s in enumerate(subtopics, 1):
        print(f"  {i}. {s}")

    print(f"\n=== Running {len(subtopics)} researcher agents in parallel ===")
    findings = []
    total_input, total_output = 0, 0
    with ThreadPoolExecutor(max_workers=len(subtopics)) as pool:
        futures = {pool.submit(run_researcher, s): s for s in subtopics}
        for fut in as_completed(futures):
            result = fut.result()
            findings.append(result)
            total_input += result["input_tokens"]
            total_output += result["output_tokens"]
            print(f"  [done] {result['subtopic']}")

    # Preserve original subtopic order for a stable, readable report
    findings.sort(key=lambda f: subtopics.index(f["subtopic"]))

    print("\n=== Manager: compiling final report ===")
    report = compile_report(topic, findings)

    print("\n" + "=" * 70)
    print(report)
    print("=" * 70)
    print(f"\nToken usage — researchers only: {total_input} in / {total_output} out")
    print("(Manager's own delegate + compile calls not included in this total.)")


if __name__ == "__main__":
    main()
