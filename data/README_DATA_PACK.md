# Candidate Data Pack

Place the official assessment files here:

```
data/
├── documents/
│   ├── 01_Support_Policy_v3_CURRENT.pdf
│   ├── 02_Support_Policy_v2_DEPRECATED.pdf
│   ├── 03_Cancellation_and_Service_Credit_SOP_v4.pdf
│   ├── 04_Product_Operations_Guide_and_Known_Issues.pdf
│   ├── 05_Northstar_Logistics_Enterprise_Agreement.pdf
│   └── 06_LumenWorks_Service_Agreement.pdf
└── ParcelPilot_Assessment_Data.xlsx
```

**Seed data is included** so the app runs immediately. On startup, the backend:

1. Loads bundled text extracts in `data/documents/seed/` (mirrors official pack content)
2. Ingests any PDFs you add (they override seed chunks with the same document ID)
3. Loads `ParcelPilot_Assessment_Data.xlsx` if present, otherwise uses `seed/assessment_data.json`

Reference time for time-based questions: **2026-03-15 09:00 UTC** (see workbook README sheet).
