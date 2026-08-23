from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.store import data_store


def detect_proactive_issues() -> list[dict[str, Any]]:
    """Internal ops view: recurring, urgent, and unusual patterns."""
    issues: list[dict[str, Any]] = []
    now = data_store.reference_time
    tickets = data_store.all_tickets()

    # SLA breaches / approaching
    for t in tickets:
        if t["status"] != "open":
            continue
        sla = datetime.fromisoformat(str(t["sla_due_at"]).replace("Z", "+00:00"))
        if sla < now:
            issues.append(
                {
                    "severity": "critical",
                    "type": "sla_breach",
                    "title": f"SLA breached: {t['ticket_id']}",
                    "detail": f"{t['subject']} — due {t['sla_due_at']}",
                    "ticket_id": t["ticket_id"],
                    "account_id": t["account_id"],
                }
            )
        elif (sla - now).total_seconds() < 3600:
            issues.append(
                {
                    "severity": "high",
                    "type": "sla_at_risk",
                    "title": f"SLA at risk: {t['ticket_id']}",
                    "detail": f"{t['subject']} — due within 1 hour",
                    "ticket_id": t["ticket_id"],
                    "account_id": t["account_id"],
                }
            )

    # Recurring product issues (same tags)
    tag_counts: dict[str, list[str]] = {}
    for t in tickets:
        if t["status"] != "open":
            continue
        for tag in t.get("tags", []):
            tag_counts.setdefault(tag, []).append(t["ticket_id"])

    for tag, ticket_ids in tag_counts.items():
        if len(ticket_ids) >= 2:
            accounts = {data_store.get_ticket(tid)["account_id"] for tid in ticket_ids}
            issues.append(
                {
                    "severity": "high" if len(accounts) > 1 else "medium",
                    "type": "recurring_issue",
                    "title": f"Recurring issue: {tag} ({len(ticket_ids)} tickets)",
                    "detail": f"Tickets: {', '.join(ticket_ids)}. Affects {len(accounts)} account(s).",
                    "ticket_ids": ticket_ids,
                    "multi_customer": len(accounts) > 1,
                }
            )

    # Incorrect historical resolutions flagged
    for t in tickets:
        if "incorrect_resolution" in t.get("tags", []):
            issues.append(
                {
                    "severity": "medium",
                    "type": "data_quality",
                    "title": f"Potentially incorrect resolution: {t['ticket_id']}",
                    "detail": f"Closed ticket resolution may conflict with current policy: {t.get('resolution')}",
                    "ticket_id": t["ticket_id"],
                }
            )

    # Sort by severity
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    issues.sort(key=lambda x: order.get(x["severity"], 9))
    return issues
