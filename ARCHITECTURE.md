# Architecture Note

## Agent design

Single orchestrator (`app/agent/orchestrator.py`) with a tool-calling loop (max 8 turns). The system prompt encodes source-priority rules, access boundaries, and confirmation requirements. Without a Groq API key, a deterministic mock agent handles the assessment example queries using the same tools.

**Customer vs internal:** Same agent core; context differs via `UserContext` (role + account_id). Customers are scoped to their account at the tool layer.

## Tool design

| Tool | Purpose |
|------|---------|
| `search_documents` | Keyword search over ingested policies, SOPs, agreements with authority ranking |
| `lookup_structured_data` | Orders, accounts, tickets, cancellation fee & service credit calculations |
| `prepare_action` | Stage escalation / ticket update / follow-up task (no side effects) |
| `confirm_action` | Execute or cancel a staged action after explicit user confirmation |

Access control is enforced inside tools (`AccessDeniedError`), not via prompt instructions alone.

## Document and structured-data handling

- **Documents:** Chunked text index built at startup from `data/documents/seed/*.txt` and any PDFs in `data/documents/`. Historical ticket resolutions are ingested as low-authority chunks tagged `HISTORICAL_TICKET`.
- **Structured data:** Loaded from `ParcelPilot_Assessment_Data.xlsx` or `data/seed/assessment_data.json`. Reference time: `2026-03-15T09:00:00Z`.

## Source reliability and conflict handling

Authority ranking (best → worst):

1. Customer agreement  
2. Current policy (v3)  
3. SOP  
4. Product guide  
5. Deprecated policy (v2) — excluded from search by default  
6. Historical tickets — context only, score penalized  

`search_documents` returns `conflicts` when deprecated policy, historical tickets, and current policy/agreements appear together. The agent is instructed to prefer agreements over general policy and to warn when historical resolutions may be wrong (e.g. TKT-4990 citing deprecated $50 fee).

## Major trade-offs

| Decision | Trade-off |
|----------|-----------|
| Keyword search vs vector RAG | Faster to ship, no embedding deps; less semantic recall on paraphrased queries |
| Mock auth vs real SSO | Simpler demo; production would use JWT/OAuth with account claims |
| In-memory pending actions | Fine for assessment; production needs Redis/DB with TTL |
| Single agent vs multi-agent | One loop is easier to debug; specialists could split doc vs ops later |
| Groq vs Gemini | Same tool-calling pattern; provider is swappable in orchestrator |

## Multi-step flow example (ORD-1001)

1. `lookup_structured_data` → order ORD-1001  
2. `lookup_structured_data` → calculate_cancellation_fee  
3. `search_documents` → Northstar enterprise agreement + policy v3  
4. Synthesize: fee waived (2/5 cancellations used), cite agreement over policy, flag TKT-4990 as incorrect historical context
