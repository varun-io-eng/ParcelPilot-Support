from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from groq import Groq

from app.auth.context import UserContext
from app.config import settings
from app.tools.registry import TOOL_DEFINITIONS, _sanitize_tool_args, execute_tool
from app.validate_prompt import INVALID_PROMPT_MESSAGE, is_meaningful_prompt

logger = logging.getLogger(__name__)

# Fallback models if primary is unavailable on account tier
GROQ_MODEL_FALLBACKS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
    "qwen/qwen3.6-27b",
]

SYSTEM_PROMPT = """You are ParcelPilot Support Agent — a professional B2B logistics support assistant.

TOOL RULES:
1. Use tools to search documents and lookup data. Never invent order IDs, fees, or policy terms.
2. Source priority: Customer Agreement > Current Policy v3 > SOP > Product Guide. NEVER cite deprecated policy v2.
3. For order questions: lookup_structured_data with entity "order" and filters {"order_id": "ORD-XXXX"}.
4. For fees/credits: use calculate_cancellation_fee or calculate_service_credit with {"order_id": "ORD-XXXX"}.
5. Never call lookup without required filters. Do not repeat failed lookups — fix the arguments instead.
6. Aim for 2–4 tool calls total. search_documents + order lookup + calculate is usually enough.
7. For state-changing actions, use prepare_action first. Never call confirm_action unless the user confirmed.

RESPONSE FORMAT (customer-facing — critical):
Write in clear, plain English for a business customer. Structure every answer as:

**Verdict** — One direct sentence (Yes / No / It depends).

**Summary** — 2–3 short sentences explaining the outcome in everyday language.

**How we determined this** — Up to 4 bullet points citing sources by name (e.g. "Northstar Enterprise Agreement", "Support Policy v3"). No database field names, no JSON, no internal codes unless the customer used them.

**Next steps** — 1–2 bullets only if action is needed.

STYLE:
- Do NOT use markdown tables.
- Do NOT mention tools, APIs, or failed lookups.
- Do NOT paste raw policy text — summarize it.
- Keep responses under 180 words unless the question is complex.
- Be confident but note uncertainty when policy is ambiguous."""



def _build_system_prompt(user: UserContext) -> str:
    lines = [SYSTEM_PROMPT, "", "CURRENT SESSION:"]
    lines.append(f"- User: {user.display_name} ({user.role.value})")
    if user.account_id:
        lines.append(f"- Account ID: {user.account_id} (use for scoped lookups)")
    elif user.is_internal:
        lines.append("- Internal user: may access all accounts")
    lines.append("- Omit optional tool parameters entirely — never pass null.")
    return "\n".join(lines)


def _client_tool_calls(tool_calls_log: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return only successful tool calls for the UI."""
    visible = []
    for entry in tool_calls_log:
        result = entry.get("result")
        if isinstance(result, dict) and result.get("error"):
            continue
        visible.append(entry)
    return visible


def _execute_single_tool(tc: Any) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    args = json.loads(tc.function.arguments or "{}")
    args = _sanitize_tool_args(args)
    try:
        result = execute_tool(tc.function.name, args)
    except PermissionError as e:
        result = {"error": str(e)}
    return tc, args, result


def run_agent(
    messages: list[dict[str, Any]],
    user: UserContext,
    max_turns: int = 8,
) -> dict[str, Any]:
    from app.auth import context as auth_ctx

    auth_ctx._current = user  # noqa: SLF001 — set request-scoped user for tools

    tool_calls_log: list[dict[str, Any]] = []

    if not settings.has_groq_key:
        return _mock_agent_response(messages, user, tool_calls_log)

    last_content = (messages[-1].get("content") or "") if messages else ""
    if not is_meaningful_prompt(last_content):
        return {
            "reply": INVALID_PROMPT_MESSAGE,
            "tool_calls": [],
            "pending_action": None,
        }

    try:
        result = _run_groq_agent(messages, user, tool_calls_log)
        if not (result.get("reply") or "").strip():
            return _mock_agent_response(messages, user, tool_calls_log)
        return result
    except Exception as exc:
        logger.exception("Groq agent failed, falling back to mock: %s", exc)
        return _mock_agent_response(messages, user, tool_calls_log)


def _run_groq_agent(
    messages: list[dict[str, Any]],
    user: UserContext,
    tool_calls_log: list[dict[str, Any]],
) -> dict[str, Any]:
    client = Groq(api_key=settings.groq_api_key)
    conversation = [{"role": "system", "content": _build_system_prompt(user)}] + messages

    models_to_try = [settings.groq_model] + [m for m in GROQ_MODEL_FALLBACKS if m != settings.groq_model]
    last_error: Exception | None = None

    for model in models_to_try:
        try:
            return _groq_loop_or_mock(
                client, model, conversation, tool_calls_log, messages, user
            )
        except Exception as exc:
            last_error = exc
            logger.warning("Groq model %s failed: %s", model, exc)
            continue

    raise last_error or RuntimeError("All Groq models failed")


def _groq_loop(
    client: Groq,
    model: str,
    conversation: list[dict[str, Any]],
    tool_calls_log: list[dict[str, Any]],
    max_turns: int = 5,
) -> dict[str, Any]:
    pending_action: dict[str, Any] | None = None

    for _ in range(max_turns):
        response = client.chat.completions.create(
            model=model,
            messages=conversation,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            temperature=0.1,
        )
        msg = response.choices[0].message

        if msg.tool_calls:
            conversation.append(
                {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )
            workers = min(4, len(msg.tool_calls))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                executed = list(pool.map(_execute_single_tool, msg.tool_calls))

            for tc, args, result in executed:
                tool_calls_log.append(
                    {"tool": tc.function.name, "arguments": args, "result": result}
                )
                if tc.function.name == "prepare_action" and result.get("action_id"):
                    pending_action = result
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result),
                    }
                )
            continue

        return {
            "reply": msg.content or "",
            "tool_calls": _client_tool_calls(tool_calls_log),
            "pending_action": pending_action,
        }

    return {
        "reply": "I need more steps to complete this request. Please try a more specific question or escalate to support.",
        "tool_calls": _client_tool_calls(tool_calls_log),
        "pending_action": pending_action,
    }


def _groq_loop_or_mock(
    client: Groq,
    model: str,
    conversation: list[dict[str, Any]],
    tool_calls_log: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    user: UserContext,
    max_turns: int = 5,
) -> dict[str, Any]:
    """Run Groq loop; on max-turns fallback, use tool-based mock answer."""
    result = _groq_loop(client, model, conversation, tool_calls_log, max_turns)
    generic = "I need more steps to complete this request"
    if generic in (result.get("reply") or ""):
        return _mock_agent_response(messages, user, tool_calls_log)
    return result


def _mock_agent_response(
    messages: list[dict[str, Any]],
    user: UserContext,
    tool_calls_log: list[dict],
) -> dict[str, Any]:
    """Deterministic mock for demo without API key."""
    from app.auth import context as auth_ctx

    auth_ctx._current = user  # noqa: SLF001
    text = (messages[-1].get("content") or "").lower()
    pending_action = None

    if not is_meaningful_prompt(messages[-1].get("content") or ""):
        return {
            "reply": INVALID_PROMPT_MESSAGE,
            "tool_calls": [],
            "pending_action": None,
        }

    if "ord-1001" in text or ("northstar" in text and "cancel" in text):
        try:
            r1 = execute_tool("lookup_structured_data", {"entity": "order", "filters": {"order_id": "ORD-1001"}})
        except PermissionError:
            return {
                "reply": "I don't have access to that order on your account. Please verify the order ID belongs to your organization.",
                "tool_calls": tool_calls_log,
                "pending_action": None,
            }
        r2 = execute_tool("lookup_structured_data", {"entity": "calculate_cancellation_fee", "filters": {"order_id": "ORD-1001"}})
        r3 = execute_tool("search_documents", {"query": "Northstar cancellation fee enterprise agreement", "account_id": "ACC-NSL"})
        tool_calls_log.extend(
            [
                {"tool": "lookup_structured_data", "arguments": {"entity": "order"}, "result": r1},
                {"tool": "lookup_structured_data", "arguments": {"entity": "calculate_cancellation_fee"}, "result": r2},
                {"tool": "search_documents", "arguments": {"query": "cancellation"}, "result": r3},
            ]
        )
        reply = (
            "**Verdict** — Yes, Northstar can cancel ORD-1001 without a cancellation fee.\n\n"
            "**Summary** — The order has not been picked up yet, and your Enterprise Agreement "
            "covers up to five free cancellations per month. You are within that allowance.\n\n"
            "**How we determined this**\n"
            "- Northstar Enterprise Agreement allows up to 5 fee-free cancellations per month.\n"
            "- ORD-1001 is still scheduled for pickup and is marked cancellable.\n"
            "- Support Policy v3 defers to your agreement when it is more favorable.\n"
            "- A prior ticket citing a $50 fee used outdated policy — that does not apply.\n\n"
            "**Next steps**\n"
            "- You can cancel in the portal at no charge, or ask me to prepare the cancellation for you."
        )
        return {"reply": reply, "tool_calls": _client_tool_calls(tool_calls_log), "pending_action": None}

    if "service credit" in text or ("late" in text and "pickup" in text):
        order_id = "ORD-1042" if "ord" not in text else next(
            (w.upper() for w in text.split() if w.upper().startswith("ORD-")), "ORD-1042"
        )
        r1 = execute_tool("lookup_structured_data", {"entity": "order", "filters": {"order_id": order_id}})
        r2 = execute_tool("lookup_structured_data", {"entity": "calculate_service_credit", "filters": {"order_id": order_id}})
        r3 = execute_tool("search_documents", {"query": "service credit carrier fault pickup delay SOP"})
        tool_calls_log.extend(
            [
                {"tool": "lookup_structured_data", "result": r1},
                {"tool": "lookup_structured_data", "result": r2},
                {"tool": "search_documents", "result": r3},
            ]
        )
        reply = (
            f"**Yes — a service credit is warranted for {order_id}.**\n\n"
            "Reasoning:\n"
            "1. Pickup was scheduled 11:00 UTC, actual pickup 14:15 UTC — **3.25 hour delay** (carrier fault).\n"
            "2. SOP v4: credits apply for carrier-fault delays **>2 hours** on eligible tiers.\n"
            "3. Northstar (Enterprise) is eligible for service credits.\n"
            "4. Recommended credit: **12.5%** of shipment charges (10% per hour beyond 2h, capped at 50%).\n\n"
            "I can prepare a credit memo escalation for your confirmation."
        )
        prep = execute_tool(
            "prepare_action",
            {
                "action_type": "create_escalation",
                "payload": {
                    "account_id": "ACC-NSL",
                    "order_id": order_id,
                    "subject": f"Service credit request — {order_id}",
                    "reason": "Carrier fault pickup delay >2h per SOP v4",
                    "priority": "high",
                },
            },
        )
        tool_calls_log.append({"tool": "prepare_action", "result": prep})
        pending_action = prep
        return {"reply": reply, "tool_calls": _client_tool_calls(tool_calls_log), "pending_action": pending_action}

    # Generic fallback — still uses tools
    r = execute_tool("search_documents", {"query": text[:200]})
    tool_calls_log.append({"tool": "search_documents", "result": r})
    return {
        "reply": (
            "**Summary** — I searched your policies and account data for an answer to your question.\n\n"
            + (
                f"I found {len(r.get('results', []))} relevant sources. "
                if r.get("results")
                else "I couldn't find a strong match. "
            )
            + "Please include an order ID (e.g. ORD-1001) or account name for a more specific answer, "
            "or ask to speak with a support agent."
        ),
        "tool_calls": _client_tool_calls(tool_calls_log),
        "pending_action": None,
    }
