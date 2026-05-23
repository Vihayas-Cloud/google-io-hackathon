from __future__ import annotations

import json
import os
from collections.abc import AsyncGenerator
from typing import Any

import litellm

from agent.prompts import SYSTEM_PROMPT
from tools.definitions import TOOL_DEFINITIONS
from tools.handlers import dispatch

MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-6")

# In-memory session store: session_id -> Session dict
_sessions: dict[str, dict[str, Any]] = {}


def get_session(session_id: str) -> dict[str, Any]:
    if session_id not in _sessions:
        _sessions[session_id] = {
            "messages": [],
            "cluster_json": None,
            "diagram": None,
            "cost_estimate": None,
            "cost_comparison": None,
        }
    return _sessions[session_id]


def delete_session(session_id: str) -> None:
    _sessions.pop(session_id, None)


def _friendly_error(exc: Exception) -> str:
    msg = str(exc)
    if (
        "429" in msg
        or "rate limit" in msg.lower()
        or "resource_exhausted" in msg.lower()
        or "quota" in msg.lower()
    ):
        return "Rate limit reached — please wait a moment and try again."
    if "401" in msg or "authentication" in msg.lower() or "api key" in msg.lower():
        return "Authentication error — check your API key configuration."
    if "503" in msg or "overloaded" in msg.lower() or "unavailable" in msg.lower():
        return "The AI service is temporarily unavailable — please try again shortly."
    if "timeout" in msg.lower():
        return "Request timed out — please try again."
    # Surface a trimmed version of the raw error for other cases
    first_line = msg.splitlines()[0] if msg else "Unknown error"
    return f"An error occurred: {first_line[:200]}"


async def run_agent(session_id: str, user_message: str) -> AsyncGenerator[dict, None]:
    """
    Run one turn of the agent loop, yielding streaming events:
      {"type": "text", "delta": "..."}
      {"type": "tool_call", "name": "...", "args": {...}}
      {"type": "tool_result", "name": "...", "result": {...}}
      {"type": "cluster_json", "data": {...}}
      {"type": "diagram", "data": "..."}
      {"type": "cost_estimate", "data": {...}}
      {"type": "cost_comparison", "data": {...}}
      {"type": "error", "message": "..."}
      {"type": "done"}
    """
    session = get_session(session_id)
    session["messages"].append({"role": "user", "content": user_message})

    MAX_ITERATIONS = 25
    MAX_REPEATED_TOOL = 8  # abort if the same tool is called this many times in a row
    iteration = 0
    last_tool_name: str | None = None
    repeated_tool_count = 0

    try:
        while True:
            if iteration >= MAX_ITERATIONS:
                yield {
                    "type": "error",
                    "message": "Agent exceeded maximum steps — the model may be stuck. Please try again or rephrase your request.",
                }
                break
            iteration += 1

            response = await _call_llm(session["messages"])
            msg = response.choices[0].message

            text_content = msg.content or ""
            tool_calls = msg.tool_calls or []

            if text_content:
                yield {"type": "text", "delta": text_content}

            if not tool_calls:
                session["messages"].append(
                    {"role": "assistant", "content": text_content}
                )
                break

            # Append assistant message with tool calls to history
            session["messages"].append(
                msg.model_dump() if hasattr(msg, "model_dump") else dict(msg)
            )

            # Execute each tool call
            for tc in tool_calls:
                tool_name = tc.function.name
                args_raw = tc.function.arguments or "{}"

                try:
                    args_parsed = (
                        json.loads(args_raw) if isinstance(args_raw, str) else args_raw
                    )
                except json.JSONDecodeError:
                    args_parsed = {}

                # Detect spinning on the same tool
                if tool_name == last_tool_name:
                    repeated_tool_count += 1
                else:
                    repeated_tool_count = 1
                    last_tool_name = tool_name

                if repeated_tool_count >= MAX_REPEATED_TOOL:
                    yield {
                        "type": "error",
                        "message": f"Agent appears stuck calling '{tool_name}' repeatedly. Please try again.",
                    }
                    return

                yield {"type": "tool_call", "name": tool_name, "args": args_parsed}

                result = await dispatch(tool_name, args_parsed)

                yield {"type": "tool_result", "name": tool_name, "result": result}

                if tool_name == "submit_cluster_json" and result.get("valid"):
                    session["cluster_json"] = result["cluster"]
                    session["diagram"] = result["diagram"]
                    yield {"type": "cluster_json", "data": result["cluster"]}
                    yield {"type": "diagram", "data": result["diagram"]}

                if tool_name == "compare_provider_costs":
                    session["cost_comparison"] = result
                    yield {"type": "cost_comparison", "data": result}
                    # Derive the chosen provider's cost_estimate from the comparison result
                    cluster = session.get("cluster_json") or args_parsed.get(
                        "cluster", {}
                    )
                    chosen = cluster.get("cloud_provider")
                    for p in result.get("providers", []):
                        if p.get("provider") == chosen:
                            cost_estimate = {
                                "provider": chosen,
                                "region": p.get("region", ""),
                                "total_monthly_usd": p["total_monthly_usd"],
                                "note": result.get("note", ""),
                                "breakdown": p["breakdown"],
                            }
                            session["cost_estimate"] = cost_estimate
                            yield {"type": "cost_estimate", "data": cost_estimate}
                            break

                session["messages"].append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tool_name,
                        "content": json.dumps(result),
                    }
                )

    except Exception as exc:
        # Pop the dangling user message so history stays clean for retry
        if session["messages"] and session["messages"][-1].get("role") == "user":
            session["messages"].pop()
        yield {"type": "error", "message": _friendly_error(exc)}

    yield {"type": "done"}


async def _call_llm(messages: list[dict]) -> Any:
    all_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    response = await litellm.acompletion(
        model=MODEL,
        messages=all_messages,
        tools=TOOL_DEFINITIONS,
        tool_choice="auto",
    )
    return response
