# Project Plan: Margin-Safe Loyalty Copilot + Customer Intelligence

Standalone supermarket loyalty analytics prototype for **Fictional Mart**.

Governing principle: **"AI prepares and recommends. People review and approve."**

## Scope

1. Stage-style baseline, break-even economics, weekly review, margin-guarded offers, HITL approvals  
2. Customer intelligence modules: segmentation, churn, CLV, cohorts, recommendations, uplift (separate experimental dataset), reward optimization  
3. FastAPI serving + Next.js partner dashboard  

## Hard rules

- Fictional store; assumed margins; public dunnhumby data (not live partner data)  
- Dunnhumby campaigns are not a randomised experiment — no causal uplift claims from them  
- Uplift demos use a separate Criteo (or synthetic) dataset; never join IDs to grocery households  
- Every recommendation figure comes from computed tables; state assumptions and missing data  
- Validate by time, never random split for behavioral labels  
- Do not commit raw data (`data/raw/` is gitignored)  

## Dataset

Primary: dunnhumby **The Complete Journey** in `data/raw/`.  
Uplift: Criteo uplift sample (optional download) or synthetic fallback.

## Acceptance

- `scripts/train_all.py` produces artifacts with selection reports and curves  
- `notebooks/demo.ipynb` runs top to bottom  
- API + dashboard serve tenant-scoped analytics for `fictional_mart`  
