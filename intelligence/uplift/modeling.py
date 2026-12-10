"""T-learner uplift on Criteo (separate from Dunnhumby — never join IDs)."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from intelligence import config


CRITEO_URL = (
    "https://huggingface.co/datasets/criteo/CriteoUplift1/resolve/main/criteo-uplift.csv.gz"
)


def download_criteo_sample(n_rows: int = 8_000, path: Path | None = None) -> Path:
    """Download/load Criteo uplift CSV (sampled for prototype speed)."""
    path = path or (config.CRITEO_RAW / "criteo_sample.parquet")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path

    # Prefer fast synthetic for offline prototype unless CRITEO_DOWNLOAD=1
    import os

    raw_csv = config.CRITEO_RAW / "criteo-uplift.csv.gz"
    if os.getenv("CRITEO_DOWNLOAD") == "1" and not raw_csv.exists():
        try:
            import urllib.request

            print("Downloading Criteo uplift sample…", flush=True)
            urllib.request.urlretrieve(CRITEO_URL, raw_csv)
        except Exception as e:
            print(f"Criteo download failed ({e}); generating synthetic uplift data.", flush=True)
            return _write_synthetic(path, n_rows)
    if not raw_csv.exists():
        print("Using synthetic uplift data (set CRITEO_DOWNLOAD=1 for real Criteo).", flush=True)
        return _write_synthetic(path, n_rows)

    # read in chunks and sample
    chunks = []
    taken = 0
    for chunk in pd.read_csv(raw_csv, compression="gzip", chunksize=50_000):
        chunks.append(chunk)
        taken += len(chunk)
        if taken >= n_rows:
            break
    df = pd.concat(chunks, ignore_index=True).head(n_rows)
    # normalize column names used across mirrors
    df.columns = [c.lower() for c in df.columns]
    df.to_parquet(path, index=False)
    return path


def _write_synthetic(path: Path, n_rows: int) -> Path:
    rng = np.random.default_rng(42)
    n = n_rows
    X = rng.normal(size=(n, 12))
    treatment = rng.integers(0, 2, size=n)
    # heterogeneous effect on feature 0
    base = 1 / (1 + np.exp(-(X[:, 0] * 0.3 + X[:, 1] * 0.1)))
    uplift = 0.15 * (X[:, 0] > 0)
    p = np.clip(base + treatment * uplift, 0.01, 0.99)
    y = rng.binomial(1, p)
    cols = {f"f{i}": X[:, i] for i in range(12)}
    df = pd.DataFrame(cols)
    df["treatment"] = treatment
    df["conversion"] = y
    df["visit"] = (y | (rng.random(n) < 0.2)).astype(int)
    df["exposure"] = 1
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    (path.parent / "SYNTHETIC_README.txt").write_text(
        "Synthetic uplift data used because Criteo download was unavailable. "
        "Do not present as real advertising or grocery results.\n",
        encoding="utf-8",
    )
    return path


def load_criteo(path: Path | None = None) -> pd.DataFrame:
    path = download_criteo_sample(path=path)
    df = pd.read_parquet(path)
    # map common schema variants
    rename = {}
    if "treatment" not in df.columns:
        for c in df.columns:
            if c in ("t", "treatment_group"):
                rename[c] = "treatment"
    if "conversion" not in df.columns:
        for c in df.columns:
            if c in ("y", "conversion_label", "label"):
                rename[c] = "conversion"
    df = df.rename(columns=rename)
    if "treatment" not in df.columns or "conversion" not in df.columns:
        raise ValueError(f"Unexpected Criteo schema: {df.columns.tolist()}")
    return df


def _feature_matrix(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    exclude = {"treatment", "conversion", "visit", "exposure", "shared_friend"}
    cols = [c for c in df.columns if c not in exclude and pd.api.types.is_numeric_dtype(df[c])]
    X = df[cols].fillna(0)
    return X, cols


def fit_t_learner(df: pd.DataFrame, artifact_dir: Path | None = None) -> dict:
    """Two-model T-learner with GridSearchCV per arm; evaluate AUUC/Qini on holdout."""
    from intelligence.uplift.evaluation import auuc_qini, plot_qini

    artifact_dir = artifact_dir or (config.ARTIFACTS / "uplift")
    artifact_dir.mkdir(parents=True, exist_ok=True)

    X, cols = _feature_matrix(df)
    t = df["treatment"].astype(int).to_numpy()
    y = df["conversion"].astype(int).to_numpy()

    # random split OK here — Criteo is an experimental uplift set, not temporal grocery
    idx = np.arange(len(df))
    train_idx, test_idx = train_test_split(idx, test_size=0.25, random_state=42, stratify=t)
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]
    t_train, t_test = t[train_idx], t[test_idx]

    def _search(X_arm, y_arm, name: str):
        candidates = {
            "logreg": (
                Pipeline(
                    [
                        ("scaler", StandardScaler()),
                        ("clf", LogisticRegression(max_iter=300)),
                    ]
                ),
                {"clf__C": [0.5, 2.0]},
            ),
            "random_forest": (
                RandomForestClassifier(n_estimators=60, random_state=42, n_jobs=1),
                {"max_depth": [3, 5]},
            ),
        }
        best_est, best_score, best_name, searches = None, -1, None, {}
        for cname, (est, grid) in candidates.items():
            gs = GridSearchCV(est, grid, scoring="roc_auc", cv=3, n_jobs=1)
            if len(np.unique(y_arm)) < 2 or len(y_arm) < 30:
                continue
            gs.fit(X_arm, y_arm)
            searches[cname] = gs
            if gs.best_score_ > best_score:
                best_score = gs.best_score_
                best_est = gs.best_estimator_
                best_name = cname
        return best_est, best_name, best_score, searches

    treat_mask = t_train == 1
    ctrl_mask = t_train == 0
    m1, n1, s1, search1 = _search(X_train[treat_mask], y_train[treat_mask], "treatment")
    m0, n0, s0, search0 = _search(X_train[ctrl_mask], y_train[ctrl_mask], "control")

    p1 = m1.predict_proba(X_test)[:, 1]
    p0 = m0.predict_proba(X_test)[:, 1]
    uplift = p1 - p0

    eval_metrics = auuc_qini(y_test, t_test, uplift)
    plot_qini(y_test, t_test, uplift, artifact_dir / "qini_curve.png")

    report = {
        "disclaimer": (
            "Criteo advertising uplift demo only. Do NOT join to Dunnhumby grocery customer IDs. "
            "Does not prove grocery campaign effects."
        ),
        "treatment_model": n1,
        "control_model": n0,
        "cv_roc_auc_treatment": s1,
        "cv_roc_auc_control": s0,
        "holdout": eval_metrics,
        "n_train": int(len(train_idx)),
        "n_test": int(len(test_idx)),
        "features": cols,
        "synthetic": (config.CRITEO_RAW / "SYNTHETIC_README.txt").exists(),
    }
    (artifact_dir / "selection_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    joblib.dump(
        {"m_treatment": m1, "m_control": m0, "features": cols, "report": report},
        artifact_dir / "selected_model.joblib",
    )
    pd.DataFrame(
        {"uplift": uplift, "y": y_test, "t": t_test, "p_t": p1, "p_c": p0}
    ).to_parquet(artifact_dir / "holdout_scores.parquet", index=False)
    return report
