# Product Note

## Additional client problem addressed: Proactive Issue Detection (Problem 1)

Implemented an internal ops dashboard at `/ops` that surfaces:

- **SLA breaches and at-risk tickets** — open tickets past or within 1 hour of SLA deadline  
- **Recurring product issues** — same tags across multiple open tickets (e.g. `label_print` affecting LumenWorks twice)  
- **Multi-customer patterns** — elevated severity when the same issue hits multiple accounts  
- **Data quality flags** — tickets tagged `incorrect_resolution` that may mislead future answers  

This gives ops a reactive chatbot *plus* a proactive view of what needs attention before customers escalate again.

## What else I would build for ParcelPilot

**Priority 1 — Trust & audit trail (Problem 2)**  
Log every answer with cited sources, tool calls, and confidence. Let agents review low-confidence responses before send. Metric: % of answers with verified citations.

**Priority 2 — Human handoff queue**  
When the agent escalates, create a structured handoff packet (order context, policy summary, recommended action) so humans don't re-research from scratch.

**Priority 3 — Real auth & RBAC**  
SSO for internal users; customer portal tokens scoped to account_id. Row-level security in data tools.

**Priority 4 — Vector RAG + OCR**  
Embed document chunks for better paraphrase matching; OCR on scanned agreements.

**Priority 5 — Feedback loop**  
Thumbs up/down on answers → fine-tune prompts and flag bad source chunks.

## Intentionally left out

- Real carrier API integrations (tracking, credit application)  
- Production database / persistent ticket store  
- Email/chat channel integrations (Slack, Zendesk)  
- Fine-tuned custom model  
- Automated credit posting without human approval for large amounts  

## Success metric

**First-contact resolution rate (FCR)** for tier-1 policy and status questions — target ≥70% without human escalation, measured weekly, segmented by query type and confidence score.

If FCR is high but escalation quality is low, the agent is over-confident. If FCR is low but escalations are well-prepared, the handoff design is working.

## AI tool usage

- **Cursor** — project scaffolding, backend agent/tools, frontend chat UI, documentation  
- **Groq API** — live LLM tool-calling for open-ended queries  
- Manual review of all agent prompts, access rules, and seed data for assessment scenarios
