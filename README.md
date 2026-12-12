# Customer Intelligence Platform

Standalone prototype: supermarket loyalty analytics with an intelligence engine, FastAPI API, and Next.js partner dashboard.

> **Disclaimer:** Public dunnhumby / Criteo data. Assumed margins. Fictional tenant (`fictional_mart`). Criteo uplift is a **separate** methodology demo — never join those IDs to grocery customers.

## Quick start

```bash
pip install -r requirements.txt

# 1) Train all modules (artifacts + selection reports + curves)
python scripts/train_all.py

# 2) API
uvicorn backend.app.main:app --reload --port 8000

# 3) Dashboard
cd dashboard
npm install
npm run dev
```

Optional Postgres: `docker compose up -d` then set  
`DATABASE_URL=postgresql+psycopg2://intelligence:intelligence@localhost:5432/intelligence`  
and `POST /api/v1/admin/sync-artifacts`.

## Notebooks

| Notebook | Focus |
|---|---|
| `demo.ipynb` | Stage walkthrough: quality → break-even → weekly review → margin guard → HITL |
| `01_segmentation.ipynb` | RFM + K-Means |
| `02_churn.ipynb` | Multi-model GridSearchCV + curves |
| `03_clv.ipynb` | Heuristic + supervised temporal holdout |
| `04_cohorts.ipynb` | Retention heatmap |
| `05_recommendations.ipynb` | Item-item + popularity metrics |
| `06_uplift_criteo.ipynb` | T-learner AUUC/Qini (Criteo only) |
| `07_rewards_decision.ipynb` | Greedy budget allocation + decision engine |
| `08_customer_journey.ipynb` | One-customer end-to-end path |

## Layout

```
intelligence/   # data, models, optimization, decision, evaluation
backend/app/    # FastAPI
dashboard/      # Next.js
artifacts/      # metrics, curves, selection reports
notebooks/      # demos
src/            # compatibility shims
```

## ML validation standard

Temporal split → candidate models → GridSearchCV (`TimeSeriesSplit` on train) → holdout metrics → curves → `selection_report.json` → only the selected artifact is served.

## API (header `X-Tenant-Id`)

- `GET /api/v1/analytics/overview|segments|churn|clv|cohorts|products|reward-economics|uplift`
- `GET /api/v1/customers/{id}/profile|recommendations|offers|loyalty`
- `POST/GET /api/v1/campaigns`, `POST /api/v1/experiments`, `GET /api/v1/experiments/{id}/results`
