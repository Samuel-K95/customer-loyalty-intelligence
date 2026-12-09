"""K-Means segmentation with silhouette and seed stability."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from intelligence import config


DEFAULT_FEATURES = [
    "recency_days",
    "frequency_lifetime",
    "monetary_lifetime",
    "avg_basket_value",
    "purchases_last_30d",
    "spend_last_30d",
    "avg_days_between_purchases",
]


def prepare_matrix(features: pd.DataFrame, cols: list[str] | None = None):
    cols = cols or [c for c in DEFAULT_FEATURES if c in features.columns]
    X = features[cols].copy()
    X = X.replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median(numeric_only=True))
    for c in cols:
        if "monetary" in c or "spend" in c or "frequency" in c:
            X[c] = np.log1p(X[c].clip(lower=0))
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    return Xs, cols, features.index, scaler


def choose_k(X: np.ndarray, k_range=range(3, 8), seed: int = 42) -> pd.DataFrame:
    rows = []
    for k in k_range:
        km = KMeans(n_clusters=k, n_init=10, random_state=seed)
        labels = km.fit_predict(X)
        sil = float(silhouette_score(X, labels)) if len(np.unique(labels)) > 1 else -1.0
        rows.append({"k": k, "silhouette": sil, "inertia": float(km.inertia_)})
    return pd.DataFrame(rows)


def seed_stability(X: np.ndarray, k: int, seeds: list[int] | None = None) -> dict:
    seeds = seeds or [0, 1, 2, 3, 4]
    label_sets = [
        KMeans(n_clusters=k, n_init=10, random_state=s).fit_predict(X) for s in seeds
    ]
    aris = []
    for i in range(len(label_sets)):
        for j in range(i + 1, len(label_sets)):
            aris.append(float(adjusted_rand_score(label_sets[i], label_sets[j])))
    return {
        "k": k,
        "mean_ari": float(np.mean(aris)) if aris else None,
        "std_ari": float(np.std(aris)) if aris else None,
        "n_seeds": len(seeds),
    }


def fit_kmeans(
    features: pd.DataFrame,
    k: int | None = None,
    cols: list[str] | None = None,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict]:
    Xs, used_cols, _, _ = prepare_matrix(features, cols)
    k_table = choose_k(Xs)
    if k is None:
        k = int(k_table.sort_values("silhouette", ascending=False).iloc[0]["k"])
    stability = seed_stability(Xs, k)
    km = KMeans(n_clusters=k, n_init=10, random_state=seed)
    labels = km.fit_predict(Xs)
    out = features.copy()
    out["kmeans_cluster"] = labels
    sil = float(silhouette_score(Xs, labels)) if len(np.unique(labels)) > 1 else None
    profile = out.groupby("kmeans_cluster")[used_cols].mean().reset_index()
    report = {
        "k": k,
        "silhouette": sil,
        "k_search": k_table.to_dict(orient="records"),
        "stability": stability,
        "features_used": used_cols,
        "cluster_sizes": {str(k_): int(v) for k_, v in out["kmeans_cluster"].value_counts().sort_index().items()},
        "profile": profile.to_dict(orient="records"),
    }
    return out, report


def save_clustering_report(report: dict, path: Path | None = None) -> Path:
    path = path or (config.ARTIFACTS / "segmentation" / "kmeans_report.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return path
