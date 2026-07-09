"""
Resilient Tool-Calling Agent
==============================
Pattern: reliability engineering around tool use — the things that separate a
demo from something you'd actually put in front of users.

Four reliability patterns are implemented, each mapped to the study guide:

1. API-level retry with exponential backoff + jitter for 429/529 (Q26, Q32)
2. Tool-level error surfacing via is_error, letting Claude self-correct (Q45, Q59)
3. Hard iteration cap to prevent infinite retry loops (Q91)
4. Human-in-the-loop confirmation before any destructive tool executes (Q90)

Run:
    python resilient_agent.py
"""

import os
import random
import time
import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
MAX_ITERATIONS = 5          # Q91: hard cap so a stuck agent can't loop forever
MAX_API_RETRIES = 4         # Q26/Q32: retries for transient API-level errors

client = anthropic.Anthropic()

# ---------------------------------------------------------------------------
# Mock tools. `flaky_api` intentionally fails ~40% of the time to force the
# retry/self-correction path to actually run during the demo.
# ---------------------------------------------------------------------------
DESTRUCTIVE_TOOLS = {"delete_account"}  # Q90: tools requiring human approval


def get_weather(city: str) -> dict:
    return {"city": city, "forecast": "Sunny, 72F"}


def flaky_api(query: str) -> dict:
    if random.random() < 0.4:
        raise RuntimeError(f"Upstream service returned HTTP 500 for query='{query}'")
    return {"query": query, "result": "ok", "data": [1, 2, 3]}


def delete_account(user_id: str) -> dict:
    return {"user_id": user_id, "status": "deleted"}


TOOL_IMPLEMENTATIONS = {
    "get_weather": lambda i: get_weather(i["city"]),
    "flaky_api": lambda i: flaky_api(i["query"]),
    "delete_account": lambda i: delete_account(i["user_id"]),
}

TOOL_SCHEMAS = [
    {
        "name": "get_weather",
        "description": "Get the current weather for a city.",
        "input_schema": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
    {
        "name": "flaky_api",
        "description": "Query an upstream data service. May intermittently fail; "
                       "if it errors, you may retry once with the same query.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "delete_account",
        "description": "Permanently delete a user account. DESTRUCTIVE — requires "
                       "human approval before execution.",
        "input_schema": {
            "type": "object",
            "properties": {"user_id": {"type": "string"}},
            "required": ["user_id"],
        },
    },
]


def call_claude_with_retry(**kwargs):
    """
    Wraps the raw API call with exponential backoff + jitter for 429 (rate limit)
    and 529 (overloaded) errors — API-level failures, distinct from tool-level
    failures handled elsewhere (Q26, Q32).
    """
    for attempt in range(MAX_API_RETRIES):
        try:
            return client.messages.create(**kwargs)
        except (anthropic.RateLimitError, anthropic.APIStatusError) as e:  # 429 / 529
            wait = (2 ** attempt) + random.uniform(0, 1)
            print(f"    [retry] API error ({e}); backing off {wait:.1f}s "
                  f"(attempt {attempt + 1}/{MAX_API_RETRIES})")
            time.sleep(wait)
    raise RuntimeError("Exceeded max API retries.")


def execute_tool_with_hitl(name: str, tool_input: dict) -> tuple[str, bool]:
    """
    Executes a tool call locally. Destructive tools pause for human approval first
    (Q90). Returns (result_text, is_error) for building the tool_result block.
    """
    if name in DESTRUCTIVE_TOOLS:
        print(f"\n    !! DESTRUCTIVE ACTION REQUESTED: {name}({tool_input}) !!")
        approved = input("    Approve this action? [y/N]: ").strip().lower() == "y"
        if not approved:
            return "Action denied by human operator.", True

    try:
        result = TOOL_IMPLEMENTATIONS[name](tool_input)
        return str(result), False
    except Exception as e:  # tool-level failure, e.g. flaky_api's simulated 500 (Q45)
        return f"Tool execution error: {e}", True


def run_agent(user_message: str):
    messages = [{"role": "user", "content": user_message}]

    for iteration in range(MAX_ITERATIONS):
        resp = call_claude_with_retry(
            model=MODEL,
            max_tokens=1024,
            tools=TOOL_SCHEMAS,
            tool_choice={"type": "auto"},
            messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})

        tool_calls = [b for b in resp.content if b.type == "tool_use"]
        if not tool_calls:
            # No more tools requested — Claude is ready to give a final answer.
            final_text = "".join(b.text for b in resp.content if b.type == "text")
            print(f"\n[Final answer after {iteration + 1} iteration(s)]:\n{final_text}")
            return final_text

        tool_results = []
        for call in tool_calls:
            print(f"    [tool_use] {call.name}({call.input})")
            result_text, is_error = execute_tool_with_hitl(call.name, call.input)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": result_text,
                    "is_error": is_error,  # Q45: lets Claude see failure and self-correct
                }
            )
        messages.append({"role": "user", "content": tool_results})

    print(f"\n[Stopped] Hit MAX_ITERATIONS={MAX_ITERATIONS} without a final answer. "
          f"This is the safety valve from Q91 — better to stop and report than loop forever.")
    return None


if __name__ == "__main__":
    print("=== Scenario 1: normal tool use ===")
    run_agent("What's the weather in Austin, TX?")

    print("\n=== Scenario 2: flaky tool forces error-recovery path ===")
    run_agent("Look up 'quarterly revenue' using the data service and tell me what you find.")

    print("\n=== Scenario 3: destructive action requires human approval ===")
    run_agent("Please delete the account for user_id 'u_12345'.")
