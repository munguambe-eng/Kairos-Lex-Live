# Kairos Lex — goAML reporting demo

Kairos Lex finds every transaction a Mozambican bank must report to the FIU (GIFIM), builds the goAML 5 XML, validates it against the official UNODC schema, and shows the whole pipeline in one dashboard.

**This is a demonstration.** Every customer, account and transaction belongs to a fictional bank, *Kairos Bank Mozambique S.A.*, generated from a fixed seed. No real bank data, code or SQL is included.

## What it shows

| Page | What it answers |
|---|---|
| Overview | How many transactions were flagged, and where each one is now: in a report, accepted by the FIU, or held for missing data |
| Reports | Every goAML file produced, with its transactions, XML preview, schema check and download |
| Held transactions | Which mandatory facts are missing, how long transactions have waited, and which customer records to fix first |
| Risk insights | Amounts kept just under the threshold, repeat accounts, channels, busy days and SWIFT counterparty countries |
| Generate from Excel | Download the template, fill in Report, Customers, Accounts and Transactions, upload it, fix what it lists, and download schema-valid goAML XML |
| How it works | The rules: thresholds, report codes, the detection cascade, the missing-data policy |

## The rules it applies

- **Three report families:** cash (CTR, threshold MZN 250,000), domestic electronic transfers (EFT, MZN 750,000) and international SWIFT transfers (IFT, MZN 750,000).
- **Splitting detection:** two or more transactions below the threshold on one account that together reach it. Checked daily, then weekly (Mon–Fri), then monthly. A transaction caught by a shorter window is never counted again.
- **Report codes:** CTR / DCTR / WCTR / MCTR, and the same pattern for EFT and IFT.
- **Missing data:** a transaction missing a mandatory goAML fact is held, never filled with invented values. Once the customer record is fixed, it goes out in a follow-up report (`-02`, `-03`…).
- **Rejections:** a rejected report is corrected and resubmitted, referencing the rejected one.
- Every XML file is checked against `goAML_XML_Schema_5.xsd` (goAML 5.0.2) before it is offered for download.

## Run it

With Docker:

```bash
docker compose up -d --build
# open http://localhost:8000
```

Without Docker (for development):

```bash
# API on :8010
cd backend
pip install -r requirements.txt
uvicorn app.main:app --port 8010

# Dashboard on :5173, proxying /api to :8010
cd frontend
npm install
npm run dev
```

The API documentation is at `/api/docs`.

## Layout

```
backend/
  app/synthetic.py   fictional bank, customers, accounts and transactions (seeded)
  app/engine.py      thresholds, splitting cascade, holds, reports and their statuses
  app/xmlgen.py      goAML 5 XML builder + XSD validation
  app/excel.py       Excel template, row checks, Excel → goAML report
  app/main.py        FastAPI: /api/* plus the built dashboard
  schema/            goAML 5.0.2 XSD
frontend/            React + TypeScript + Vite, custom SVG charts
Dockerfile           two stages: builds the dashboard, then serves it with the API
docker-compose.yml
DEPLOY.md            putting it on lex.kairos.co.mz
```

© Kairos Lda — Maputo, Mozambique
