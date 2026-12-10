"""Popularity + item-item co-occurrence recommendations with temporal eval."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import json
import numpy as np
import pandas as pd

from intelligence import config


def popularity_scores(sales: pd.DataFrame, top_n: int = 100) -> pd.DataFrame:
    pop = (
        sales.groupby("product_id")
        .agg(n_baskets=("basket_id", "nunique"), revenue=("sales_value", "sum"))
        .sort_values("n_baskets", ascending=False)
        .head(top_n)
        .reset_index()
    )
    pop["score"] = pop["n_baskets"] / pop["n_baskets"].max()
    pop["type"] = "popularity"
    pop["reason"] = "Popular in store"
    return pop


def build_item_item(
    sales: pd.DataFrame,
    min_pair_count: int = 5,
    top_k_neighbors: int = 20,
) -> dict[int, list[tuple[int, float]]]:
    """Co-occurrence within baskets; score = count / sqrt(freq_i * freq_j)."""
    basket_items = (
        sales.groupby("basket_id")["product_id"]
        .apply(lambda s: sorted(set(s.dropna().astype(int))))
        .tolist()
    )
    freq: dict[int, int] = defaultdict(int)
    pair: dict[tuple[int, int], int] = defaultdict(int)
    for items in basket_items:
        for i in items:
            freq[i] += 1
        for a_i, a in enumerate(items):
            for b in items[a_i + 1 :]:
                pair[(a, b)] += 1
                pair[(b, a)] += 1

    neighbors: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for (a, b), c in pair.items():
        if c < min_pair_count:
            continue
        score = c / np.sqrt(freq[a] * freq[b])
        neighbors[a].append((b, float(score)))
    for a in neighbors:
        neighbors[a].sort(key=lambda x: x[1], reverse=True)
        neighbors[a] = neighbors[a][:top_k_neighbors]
    return dict(neighbors)


def recommend_for_customer(
    customer_id,
    sales: pd.DataFrame,
    neighbors: dict,
    popularity: pd.DataFrame,
    as_of_day: int,
    k: int = 10,
) -> list[dict]:
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    hist = sales[(sales[id_col] == customer_id) & (sales["day"] <= as_of_day)]
    purchased = set(hist["product_id"].dropna().astype(int))
    scores: dict[int, float] = defaultdict(float)
    reasons: dict[int, str] = {}
    for pid in purchased:
        for nb, sc in neighbors.get(int(pid), []):
            if nb in purchased:
                continue
            scores[nb] += sc
            reasons[nb] = "Frequently purchased together"
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    out = []
    for pid, sc in ranked[:k]:
        out.append(
            {
                "product_id": int(pid),
                "score": float(sc),
                "type": "complementary",
                "reason": reasons.get(pid, "Item-item affinity"),
            }
        )
    if len(out) < k:
        for _, row in popularity.iterrows():
            pid = int(row["product_id"])
            if pid in purchased or any(r["product_id"] == pid for r in out):
                continue
            out.append(
                {
                    "product_id": pid,
                    "score": float(row["score"]) * 0.1,
                    "type": "popularity",
                    "reason": "Popular fallback",
                }
            )
            if len(out) >= k:
                break
    return out


def replenishment_suggestions(
    sales: pd.DataFrame,
    customer_id,
    as_of_day: int,
    top_n: int = 5,
) -> list[dict]:
    """Products whose median interpurchase gap suggests they are due soon."""
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    hist = sales[(sales[id_col] == customer_id) & (sales["day"] <= as_of_day)]
    out = []
    for pid, g in hist.groupby("product_id"):
        days = np.sort(g["day"].unique())
        if len(days) < 3:
            continue
        gaps = np.diff(days)
        med = float(np.median(gaps))
        since = as_of_day - int(days[-1])
        if since >= 0.8 * med:
            urgency = since / med if med else 0
            out.append(
                {
                    "product_id": int(pid),
                    "score": float(urgency),
                    "type": "replenishment",
                    "reason": f"Usually every ~{med:.0f} days; last bought {since} days ago",
                }
            )
    out.sort(key=lambda x: x["score"], reverse=True)
    return out[:top_n]


def recall_at_k(recommended: list[int], actual: set[int], k: int) -> float:
    if not actual:
        return np.nan
    rec = recommended[:k]
    return len(set(rec) & actual) / len(actual)


def precision_at_k(recommended: list[int], actual: set[int], k: int) -> float:
    rec = recommended[:k]
    if not rec:
        return 0.0
    return len(set(rec) & actual) / len(rec)


def ndcg_at_k(recommended: list[int], actual: set[int], k: int) -> float:
    if not actual:
        return np.nan
    dcg = 0.0
    for i, pid in enumerate(recommended[:k]):
        if pid in actual:
            dcg += 1.0 / np.log2(i + 2)
    ideal = sum(1.0 / np.log2(i + 2) for i in range(min(k, len(actual))))
    return float(dcg / ideal) if ideal else 0.0


def evaluate_recommendations(
    sales: pd.DataFrame,
    train_day_end: int,
    k: int = 10,
    n_customers: int = 100,
) -> dict:
    train = sales[sales["day"] <= train_day_end]
    test = sales[sales["day"] > train_day_end]
    neighbors = build_item_item(train, min_pair_count=3)
    pop = popularity_scores(train)
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    customers = (
        train.groupby(id_col)["day"].max().sort_values(ascending=False).head(n_customers).index
    )
    metrics = {"recall": [], "precision": [], "ndcg": []}
    for cid in customers:
        actual = set(
            test.loc[test[id_col] == cid, "product_id"].dropna().astype(int)
        )
        if not actual:
            continue
        recs = recommend_for_customer(cid, train, neighbors, pop, train_day_end, k=k)
        rids = [r["product_id"] for r in recs]
        metrics["recall"].append(recall_at_k(rids, actual, k))
        metrics["precision"].append(precision_at_k(rids, actual, k))
        metrics["ndcg"].append(ndcg_at_k(rids, actual, k))
    summary = {
        f"{m}@{k}": float(np.nanmean(vs)) if vs else None for m, vs in metrics.items()
    }
    summary["n_eval_customers"] = len(metrics["recall"])
    summary["train_day_end"] = train_day_end
    return summary


def persist_recommendation_artifact(
    sales: pd.DataFrame,
    as_of_day: int,
    artifact_dir: Path | None = None,
    n_customers: int = 50,
) -> Path:
    artifact_dir = artifact_dir or (config.ARTIFACTS / "recommendations")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    hist = sales[sales["day"] <= as_of_day]
    neighbors = build_item_item(hist, min_pair_count=3)
    pop = popularity_scores(hist)
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    customers = hist[id_col].drop_duplicates().head(n_customers)
    rows = []
    for cid in customers:
        for r in recommend_for_customer(cid, hist, neighbors, pop, as_of_day):
            rows.append({"tenant_id": config.TENANT_ID, "customer_id": cid, **r})
        for r in replenishment_suggestions(hist, cid, as_of_day):
            rows.append({"tenant_id": config.TENANT_ID, "customer_id": cid, **r})
    df = pd.DataFrame(rows)
    df.to_parquet(artifact_dir / "product_recommendations.parquet", index=False)
    # eval
    max_day = int(sales["day"].max())
    cut = min(as_of_day, max_day - 30)
    summary = evaluate_recommendations(sales, cut, k=10, n_customers=80)
    (artifact_dir / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    # serialize neighbors lightly
    serial = {str(k): v[:10] for k, v in list(neighbors.items())[:500]}
    (artifact_dir / "item_neighbors_sample.json").write_text(
        json.dumps(serial), encoding="utf-8"
    )
    return artifact_dir
