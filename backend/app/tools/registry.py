from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.auth.context import UserContext, get_current_user
from app.db.store import data_store
from app.documents.index import doc_index


class AccessDeniedError(PermissionError):
    pass


def search_documents(query: str, account_id: str | None = None) -> dict[str, Any]:
    user = get_current_user()
    scope = account_id or user.account_id
    if account_id and not user.can_access_account(account_id):
        raise AccessDeniedError(f"Not authorized to search documents for account {account_id}")

    results = doc_index.search(query=query, account_id=scope)
    conflicts = _detect_conflicts(results)
    return {
        "tool": "search_documents",
        "query": query,
        "account_scope": scope,
        "results": results,
        "conflicts": conflicts,
        "guidance": (
            "Prefer CUSTOMER_AGREEMENT > CURRENT_POLICY > SOP > PRODUCT_GUIDE. "
            "Ignore DEPRECATED and treat HISTORICAL_TICKET as context only."
        ),
    }


def _detect_conflicts(results: list[dict]) -> list[dict]:
    authorities = {r["authority"] for r in results}
    conflicts = []
    if "DEPRECATED" in {r["authority"] for r in results if r.get("deprecated")} and "CURRENT_POLICY" in authorities:
        conflicts.append(
            {
                "type": "deprecated_vs_current",
                "message": "Deprecated policy v2 found — use CURRENT_POLICY v3 instead",
            }
        )
    if "HISTORICAL_TICKET" in authorities and "CURRENT_POLICY" in authorities:
        conflicts.append(
            {
                "type": "historical_vs_policy",
                "message": "Historical ticket resolution may conflict with current policy — verify before citing",
            }
        )
    if "CUSTOMER_AGREEMENT" in authorities and "CURRENT_POLICY" in authorities:
        conflicts.append(
            {
                "type": "agreement_override",
                "message": "Customer agreement may override general policy — apply more favorable terms",
            }
        )
    return conflicts


def lookup_structured_data(
    entity: str,
    filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    user = get_current_user()
    filters = filters or {}
    entity = entity.lower()

    if entity == "order":
        order_id = filters.get("order_id")
        if not order_id:
            return {"error": "order_id required"}
        order = data_store.get_order(order_id)
        if not order:
            return {"error": f"Order {order_id} not found"}
        if not user.can_access_account(order["account_id"]):
            raise AccessDeniedError(f"Not authorized to view order {order_id}")
        account = data_store.get_account(order["account_id"])
        return {"tool": "lookup_structured_data", "entity": "order", "data": order, "account": account}

    if entity == "account":
        account_id = filters.get("account_id") or user.account_id
        if not account_id:
            return {"error": "account_id required"}
        if not user.can_access_account(account_id):
            raise AccessDeniedError(f"Not authorized to view account {account_id}")
        account = data_store.get_account(account_id)
        if not account:
            return {"error": f"Account {account_id} not found"}
        cancels = data_store.cancellations_this_month.get(account_id, 0)
        return {
            "tool": "lookup_structured_data",
            "entity": "account",
            "data": account,
            "cancellations_used_this_month": cancels,
        }

    if entity == "ticket":
        ticket_id = filters.get("ticket_id")
        account_id = filters.get("account_id")
        if ticket_id:
            ticket = data_store.get_ticket(ticket_id)
            if not ticket:
                return {"error": f"Ticket {ticket_id} not found"}
            if not user.can_access_account(ticket["account_id"]):
                raise AccessDeniedError(f"Not authorized to view ticket {ticket_id}")
            return {"tool": "lookup_structured_data", "entity": "ticket", "data": ticket}
        if account_id:
            if not user.can_access_account(account_id):
                raise AccessDeniedError(f"Not authorized to view tickets for {account_id}")
            return {
                "tool": "lookup_structured_data",
                "entity": "tickets",
                "data": data_store.tickets_for_account(account_id),
            }
        if user.is_internal:
            return {
                "tool": "lookup_structured_data",
                "entity": "tickets",
                "data": data_store.all_tickets(),
            }
        if user.account_id:
            return {
                "tool": "lookup_structured_data",
                "entity": "tickets",
                "data": data_store.tickets_for_account(user.account_id),
            }
        return {"error": "ticket_id or account_id required"}

    if entity == "calculate_service_credit":
        order_id = filters.get("order_id")
        if not order_id:
            return {"error": "order_id required"}
        order = data_store.get_order(order_id)
        if not order:
            return {"error": f"Order {order_id} not found"}
        if not user.can_access_account(order["account_id"]):
            raise AccessDeniedError(f"Not authorized")
        account = data_store.get_account(order["account_id"])
        delay = _pickup_delay_hours(order)
        eligible = account and account.get("service_credit_eligible", False)
        credit_pct = 0.0
        if delay and delay > 2 and eligible:
            credit_pct = min((delay - 2) * 10, 50)
        return {
            "tool": "lookup_structured_data",
            "entity": "calculate_service_credit",
            "order_id": order_id,
            "pickup_delay_hours": round(delay, 2) if delay else None,
            "account_tier": account.get("tier") if account else None,
            "eligible": eligible and bool(delay and delay > 2),
            "recommended_credit_pct_of_charges": credit_pct,
            "reference_time_utc": data_store.reference_time.isoformat(),
        }

    if entity == "calculate_cancellation_fee":
        order_id = filters.get("order_id")
        if not order_id:
            return {"error": "order_id required"}
        order = data_store.get_order(order_id)
        if not order:
            return {"error": f"Order {order_id} not found"}
        if not user.can_access_account(order["account_id"]):
            raise AccessDeniedError(f"Not authorized")
        account = data_store.get_account(order["account_id"])
        used = data_store.cancellations_this_month.get(order["account_id"], 0)
        fee = 0
        reason = []
        if not order.get("cancellable", True):
            fee = None
            reason.append("Order not cancellable (already picked up or delivered)")
        elif account and account.get("cancellation_fee_waived") and used < account.get("monthly_cancellation_allowance", 0):
            fee = 0
            reason.append(f"Enterprise allowance: {used}/{account['monthly_cancellation_allowance']} used — fee waived")
        elif account and account.get("tier") == "Enterprise":
            fee = 0
            reason.append("Enterprise agreement waives fee")
        else:
            fee = order.get("cancellation_fee_usd", 25)
            reason.append("Standard policy v3 fee applies")
        return {
            "tool": "lookup_structured_data",
            "entity": "calculate_cancellation_fee",
            "order_id": order_id,
            "fee_usd": fee,
            "cancellations_used_this_month": used,
            "reasoning": reason,
        }

    return {"error": f"Unknown entity: {entity}. Use order, account, ticket, calculate_service_credit, calculate_cancellation_fee"}


def _pickup_delay_hours(order: dict) -> float | None:
    sched = order.get("pickup_scheduled_at")
    actual = order.get("pickup_actual_at")
    if not sched or not actual:
        return None
    s = datetime.fromisoformat(str(sched).replace("Z", "+00:00"))
    a = datetime.fromisoformat(str(actual).replace("Z", "+00:00"))
    return (a - s).total_seconds() / 3600


# --- Pending actions (confirmation required) ---

_pending_actions: dict[str, dict[str, Any]] = {}


def prepare_action(action_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    user = get_current_user()
    action_id = str(uuid.uuid4())[:8]

    if action_type == "create_escalation":
        account_id = payload.get("account_id") or user.account_id
        if account_id and not user.can_access_account(account_id):
            raise AccessDeniedError("Not authorized to escalate for this account")
        summary = {
            "action_type": "create_escalation",
            "account_id": account_id,
            "subject": payload.get("subject", "Escalation requested"),
            "reason": payload.get("reason", ""),
            "order_id": payload.get("order_id"),
            "priority": payload.get("priority", "high"),
        }
    elif action_type == "update_ticket":
        ticket_id = payload.get("ticket_id")
        ticket = data_store.get_ticket(ticket_id) if ticket_id else None
        if not ticket:
            return {"error": f"Ticket {ticket_id} not found"}
        if not user.can_access_account(ticket["account_id"]):
            raise AccessDeniedError("Not authorized")
        summary = {
            "action_type": "update_ticket",
            "ticket_id": ticket_id,
            "status": payload.get("status", ticket["status"]),
            "note": payload.get("note", ""),
        }
    elif action_type == "create_followup_task":
        account_id = payload.get("account_id") or user.account_id
        if account_id and not user.can_access_account(account_id):
            raise AccessDeniedError("Not authorized")
        summary = {
            "action_type": "create_followup_task",
            "account_id": account_id,
            "title": payload.get("title", "Follow-up task"),
            "due_in_hours": payload.get("due_in_hours", 24),
        }
    else:
        return {"error": f"Unknown action_type: {action_type}"}

    _pending_actions[action_id] = {
        "id": action_id,
        "summary": summary,
        "requested_by": user.user_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "pending_confirmation",
    }
    return {
        "tool": "prepare_action",
        "action_id": action_id,
        "requires_confirmation": True,
        "preview": summary,
        "message": "Action prepared. User must confirm before execution.",
    }


def confirm_action(action_id: str, confirmed: bool = True) -> dict[str, Any]:
    user = get_current_user()
    pending = _pending_actions.get(action_id)
    if not pending:
        return {"error": f"No pending action {action_id}"}
    if pending["requested_by"] != user.user_id and not user.is_internal:
        raise AccessDeniedError("Not authorized to confirm this action")

    if not confirmed:
        pending["status"] = "cancelled"
        return {"tool": "confirm_action", "action_id": action_id, "status": "cancelled"}

    summary = pending["summary"]
    result: dict[str, Any] = {
        "tool": "confirm_action",
        "action_id": action_id,
        "status": "executed",
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "mock": True,
    }

    if summary["action_type"] == "create_escalation":
        esc_id = f"ESC-{action_id.upper()}"
        result["escalation_id"] = esc_id
        result["message"] = f"Escalation {esc_id} created and routed to support queue"
    elif summary["action_type"] == "update_ticket":
        ticket = data_store.get_ticket(summary["ticket_id"])
        if ticket:
            ticket["status"] = summary["status"]
            if summary.get("note"):
                ticket["notes"] = summary["note"]
        result["message"] = f"Ticket {summary['ticket_id']} updated to {summary['status']}"
    elif summary["action_type"] == "create_followup_task":
        task_id = f"TASK-{action_id.upper()}"
        result["task_id"] = task_id
        result["message"] = f"Follow-up task {task_id} created"

    pending["status"] = "executed"
    return result


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "Search policies, SOPs, product docs, and customer agreements. Returns ranked results with reliability notes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_structured_data",
            "description": "Look up orders, accounts, tickets, or run calculations (cancellation fee, service credit).",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity": {
                        "type": "string",
                        "enum": [
                            "order",
                            "account",
                            "ticket",
                            "calculate_service_credit",
                            "calculate_cancellation_fee",
                        ],
                    },
                    "filters": {
                        "type": "object",
                        "description": "e.g. order_id, account_id, ticket_id",
                        "additionalProperties": True,
                    },
                },
                "required": ["entity"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "prepare_action",
            "description": "Prepare a state-changing action (escalation, ticket update, follow-up). Requires user confirmation before execution.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {
                        "type": "string",
                        "enum": ["create_escalation", "update_ticket", "create_followup_task"],
                    },
                    "payload": {"type": "object"},
                },
                "required": ["action_type", "payload"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_action",
            "description": "Execute or cancel a previously prepared action after user confirmation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_id": {"type": "string"},
                    "confirmed": {"type": "boolean", "default": True},
                },
                "required": ["action_id"],
            },
        },
    },
]


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    arguments = _sanitize_tool_args(arguments)
    if name == "search_documents":
        return search_documents(**arguments)
    if name == "lookup_structured_data":
        return lookup_structured_data(**arguments)
    if name == "prepare_action":
        return prepare_action(**arguments)
    if name == "confirm_action":
        return confirm_action(**arguments)
    return {"error": f"Unknown tool: {name}"}


def _sanitize_tool_args(arguments: dict[str, Any]) -> dict[str, Any]:
    """Drop null/empty optional fields so tool calls stay schema-valid."""
    cleaned: dict[str, Any] = {}
    for key, value in arguments.items():
        if value is None:
            continue
        if isinstance(value, dict):
            nested = _sanitize_tool_args(value)
            if nested:
                cleaned[key] = nested
            continue
        cleaned[key] = value
    return cleaned
