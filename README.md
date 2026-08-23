# ParcelPilot Support Agent

AI-powered customer support and internal ops assistant for ParcelPilot B2B logistics.

**Stack:** Next.js 14 · FastAPI · Groq (with mock agent fallback)

## Features

- **Customer chatbot** — account-scoped support for cancellations, credits, policies
- **Internal ops chatbot** — cross-account investigation for support staff
- **3+ agent tools** — document search, structured data lookup/calculation, state-changing actions
- **Confirmation before actions** — escalations/ticket updates require explicit user confirm
- **Source reliability** — ranks agreements > policy > SOP; flags deprecated docs & bad ticket history
- **Proactive issue detection** — internal dashboard for SLA breaches, recurring issues, data quality flags

## Quick start

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

Open http://localhost:3000 (customer) · http://localhost:3000/ops (internal)

### Data pack

Bundled seed data in `data/seed/` and `data/documents/seed/` runs out of the box.  
Drop official PDFs and `ParcelPilot_Assessment_Data.xlsx` into `data/` to replace seed data.

### Demo users (mock auth)

| Key | Role | Account |
|-----|------|---------|
| `northstar` | Customer | ACC-NSL (Northstar Logistics) |
| `lumenworks` | Customer | ACC-LWM (LumenWorks) |
| `agent` | Support agent | All accounts |
| `ops` | Ops manager | All accounts |

### Example queries

- Can Northstar cancel ORD-1001 without a cancellation fee? Explain why.
- A pickup is three hours late because of carrier fault. Should I get a service credit?

## Tests

```bash
cd backend
pytest -v
```

## Deployment

- **Backend:** Railway / Render — `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Frontend:** Vercel — set `NEXT_PUBLIC_API_URL` to backend URL

## Docs

- [ARCHITECTURE.md](./ARCHITECTURE.md) — agent, tools, reliability design
- [PRODUCT.md](./PRODUCT.md) — product decisions and roadmap

## AI tools used

Cursor AI assistant for scaffolding, implementation, and documentation. Groq API for live agent inference.

## Author

Varun Khera
