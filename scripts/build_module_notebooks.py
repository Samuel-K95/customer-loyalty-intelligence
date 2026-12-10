"""Create per-module training notebooks (thin wrappers around intelligence APIs)."""

from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks"


def write(name: str, title: str, code: str, md_extra: str = ""):
    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(f"# {title}\n\n{md_extra}\n\n> Prototype / public data. Fictional Mart — not live partner results.\n"),
        nbf.v4.new_code_cell(
            "import sys\nfrom pathlib import Path\n"
            "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "sys.path.insert(0, str(ROOT))\n" + code
        ),
    ]
    nb["cells"] = cells
    out = NB / name
    nbf.write(nb, out)
    print("wrote", out)


write(
    "01_segmentation.ipynb",
    "Segmentation — RFM + K-Means",
    """
from intelligence.data.ingestion import load_all
from intelligence.data.feature_engineering import build_customer_features
from intelligence.segmentation.rfm import rfm_table, segment_summary
from intelligence.segmentation.clustering import fit_kmeans, choose_k, prepare_matrix

sales = load_all()['sales']
as_of = int(sales['day'].max()) - 35
feats = build_customer_features(sales, as_of)
rfm = rfm_table(sales, as_of)
display(segment_summary(rfm))
Xs, cols, _, _ = prepare_matrix(feats)
display(choose_k(Xs))
assigned, report = fit_kmeans(feats)
print('k', report['k'], 'silhouette', report['silhouette'], 'stability', report['stability'])
""",
    "Silhouette + seed stability before naming clusters.",
)

write(
    "02_churn.ipynb",
    "Churn — multi-model GridSearchCV",
    """
from intelligence.data.ingestion import load_all
from intelligence.retention.churn import build_churn_dataset, train_churn_models

sales = load_all()['sales']
as_of = int(sales['day'].max()) - 35
days = list(range(int(sales['day'].min()) + 90, as_of + 1, 30))
ds = build_churn_dataset(sales, days)
cut = sorted(ds['as_of_day'].unique())
train_cut = cut[max(0, int(len(cut)*0.7)-1)]
out = train_churn_models(ds, train_cut)
display(out['metrics_table'])
print('selected', out['selected'])
""",
    "Temporal holdout. ROC/PR/calibration + CV train/valid curves in artifacts/churn.",
)

write(
    "03_clv.ipynb",
    "CLV — heuristic + supervised comparison",
    """
from intelligence.data.ingestion import load_all
from intelligence.clv.prediction import build_clv_dataset, train_clv_models

sales = load_all()['sales']
as_of = int(sales['day'].max()) - 95
days = list(range(int(sales['day'].min()) + 90, as_of + 1, 30))
ds = build_clv_dataset(sales, days, horizon_days=90)
cut = sorted(ds['as_of_day'].unique())
train_cut = cut[max(0, int(len(cut)*0.7)-1)]
out = train_clv_models(ds, train_cut)
display(out['metrics_table'])
print('selected', out['selected'], 'heuristic MAE', out['heuristic_holdout_mae'])
""",
)

write(
    "04_cohorts.ipynb",
    "Cohort retention",
    """
from intelligence.data.ingestion import load_all
from intelligence.retention.cohort import cohort_retention
import matplotlib.pyplot as plt

sales = load_all()['sales']
table, heat = cohort_retention(sales)
display(heat.head())
plt.figure(figsize=(8,4))
plt.imshow(heat.fillna(0).values, aspect='auto')
plt.title('Cohort retention heatmap')
plt.colorbar()
plt.show()
""",
)

write(
    "05_recommendations.ipynb",
    "Recommendations — item-item + popularity",
    """
from intelligence.data.ingestion import load_all
from intelligence.recommendations.collaborative_filtering import persist_recommendation_artifact, evaluate_recommendations
import json

sales = load_all()['sales']
as_of = int(sales['day'].max()) - 35
d = persist_recommendation_artifact(sales, as_of)
print(json.loads((d/'metrics.json').read_text()))
""",
)

write(
    "06_uplift_criteo.ipynb",
    "Uplift — Criteo T-learner (separate dataset)",
    """
from intelligence.uplift.modeling import load_criteo, fit_t_learner

print('WARNING: Do not join Criteo IDs to Dunnhumby grocery customers.')
df = load_criteo()
report = fit_t_learner(df)
print(report['holdout'])
print(report['disclaimer'])
""",
)

write(
    "07_rewards_decision.ipynb",
    "Reward optimization + decision engine",
    """
import pandas as pd
from intelligence import config
from intelligence.optimization.rewards import greedy_allocate, persist_allocation
from intelligence.decision.decision_engine import build_customer_decision

churn = pd.read_parquet(config.ARTIFACTS/'churn'/'churn_scores.parquet')
clv = pd.read_parquet(config.ARTIFACTS/'clv'/'clv_scores.parquet')
cand = churn.merge(clv, on=['customer_id','tenant_id','as_of_day'], how='left')
cand['monthly_spend'] = cand.get('spend_last_30d', cand['clv_revenue']/12)
cand['department'] = 'BAKERY'
alloc = greedy_allocate(cand.head(150), budget=1500)
persist_allocation(alloc, 1500)
display(alloc.head())
print(build_customer_decision(alloc.iloc[0]['customer_id'], 'At risk', float(alloc.iloc[0]['churn_proba']), float(alloc.iloc[0].get('clv_profit_assumed',0)), float(alloc.iloc[0]['monthly_spend']), 'BAKERY', 0.01, []))
""",
)

write(
    "08_customer_journey.ipynb",
    "End-to-end customer journey demo",
    """
from intelligence.data.ingestion import load_all
from intelligence.data.feature_engineering import build_customer_features
from intelligence.segmentation.rfm import rfm_table
from intelligence.decision.decision_engine import build_customer_decision
from intelligence.recommendations.collaborative_filtering import recommend_for_customer, build_item_item, popularity_scores
from intelligence import config
import pandas as pd

sales = load_all()['sales']
as_of = int(sales['day'].max()) - 35
rfm = rfm_table(sales, as_of)
feats = build_customer_features(sales, as_of)
churn = pd.read_parquet(config.ARTIFACTS/'churn'/'churn_scores.parquet')
clv = pd.read_parquet(config.ARTIFACTS/'clv'/'clv_scores.parquet')
cid = int(churn.sort_values('churn_proba', ascending=False).iloc[0]['customer_id'])
seg = rfm.loc[rfm['household_key']==cid, 'segment'].iloc[0]
cp = float(churn.loc[churn['customer_id']==cid, 'churn_proba'].iloc[0])
cv = float(clv.loc[clv['customer_id']==cid, 'clv_profit_assumed'].iloc[0])
hist = sales[sales['day']<=as_of]
recs = recommend_for_customer(cid, hist, build_item_item(hist), popularity_scores(hist), as_of)
decision = build_customer_decision(cid, seg, cp, cv, float(feats.loc[feats['customer_id']==cid,'spend_last_30d'].iloc[0]), 'BAKERY', 0.01, recs)
print(decision)
""",
    "One customer: features → RFM → churn/CLV → recs → decision (HITL still required).",
)
