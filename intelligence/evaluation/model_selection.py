"""Train/validation, GridSearchCV, curves, and selection reports.

Ship rule: only the selected model artifact is loaded by the API.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit


@dataclass
class CandidateResult:
    name: str
    best_params: dict
    cv_mean: float
    cv_std: float
    holdout_metrics: dict
    estimator: Any = None
    search: Any = None


@dataclass
class SelectionReport:
    task: str
    selected_model: str
    scoring: str
    candidates: list[CandidateResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "task": self.task,
            "selected_model": self.selected_model,
            "scoring": self.scoring,
            "notes": self.notes,
            "candidates": [
                {
                    "name": c.name,
                    "best_params": c.best_params,
                    "cv_mean": c.cv_mean,
                    "cv_std": c.cv_std,
                    "holdout_metrics": c.holdout_metrics,
                }
                for c in self.candidates
            ],
        }


def temporal_split_by_key(
    df: pd.DataFrame,
    time_col: str,
    train_end: float | int,
    valid_end: float | int | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame | None]:
    """Split rows by a time column. Never shuffle across time."""
    train = df[df[time_col] <= train_end].copy()
    if valid_end is None:
        valid = df[df[time_col] > train_end].copy()
        return train, valid, None
    valid = df[(df[time_col] > train_end) & (df[time_col] <= valid_end)].copy()
    test = df[df[time_col] > valid_end].copy()
    return train, valid, test


def run_grid_search(
    estimator: BaseEstimator,
    param_grid: dict,
    X_train: np.ndarray | pd.DataFrame,
    y_train: np.ndarray | pd.Series,
    scoring: str = "roc_auc",
    cv_splits: int = 3,
    n_jobs: int = -1,
) -> GridSearchCV:
    """GridSearchCV with TimeSeriesSplit on the training window only."""
    n = len(y_train)
    n_splits = min(cv_splits, max(2, n // 50))
    n_splits = min(n_splits, n - 1) if n > 2 else 2
    cv = TimeSeriesSplit(n_splits=max(2, n_splits))
    search = GridSearchCV(
        estimator=estimator,
        param_grid=param_grid,
        scoring=scoring,
        cv=cv,
        n_jobs=1,  # Windows-stable; avoid process storms
        refit=True,
        return_train_score=True,
    )
    search.fit(X_train, y_train)
    return search


def classification_holdout_metrics(
    y_true, y_proba, threshold: float = 0.5
) -> dict:
    y_pred = (np.asarray(y_proba) >= threshold).astype(int)
    y_true = np.asarray(y_true).astype(int)
    out = {
        "roc_auc": float(roc_auc_score(y_true, y_proba)) if len(np.unique(y_true)) > 1 else None,
        "pr_auc": float(average_precision_score(y_true, y_proba)) if len(np.unique(y_true)) > 1 else None,
        "brier": float(brier_score_loss(y_true, y_proba)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "n": int(len(y_true)),
        "positive_rate": float(y_true.mean()),
    }
    return out


def regression_holdout_metrics(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)) if len(y_true) > 1 else None,
        "n": int(len(y_true)),
    }


def compare_classifiers(
    candidates: dict[str, tuple[BaseEstimator, dict]],
    X_train,
    y_train,
    X_valid,
    y_valid,
    scoring: str = "roc_auc",
    task: str = "churn",
) -> SelectionReport:
    """Fit each candidate with GridSearchCV; pick best by holdout ROC-AUC (fallback CV)."""
    results: list[CandidateResult] = []
    for name, (est, grid) in candidates.items():
        search = run_grid_search(clone(est), grid, X_train, y_train, scoring=scoring)
        if hasattr(search.best_estimator_, "predict_proba"):
            proba = search.best_estimator_.predict_proba(X_valid)[:, 1]
        else:
            # decision_function scaled to 0-1-ish
            raw = search.best_estimator_.decision_function(X_valid)
            proba = (raw - raw.min()) / (raw.max() - raw.min() + 1e-9)
        metrics = classification_holdout_metrics(y_valid, proba)
        results.append(
            CandidateResult(
                name=name,
                best_params=search.best_params_,
                cv_mean=float(search.best_score_),
                cv_std=float(
                    search.cv_results_["std_test_score"][search.best_index_]
                ),
                holdout_metrics=metrics,
                estimator=search.best_estimator_,
                search=search,
            )
        )

    def _key(c: CandidateResult):
        auc = c.holdout_metrics.get("roc_auc")
        return auc if auc is not None else c.cv_mean

    selected = max(results, key=_key)
    return SelectionReport(
        task=task,
        selected_model=selected.name,
        scoring=scoring,
        candidates=results,
        notes=[
            "Temporal holdout used for final metrics.",
            "GridSearchCV + TimeSeriesSplit on training window only.",
            f"Selected by holdout ROC-AUC (fallback CV): {selected.name}",
        ],
    )


def compare_regressors(
    candidates: dict[str, tuple[BaseEstimator, dict]],
    X_train,
    y_train,
    X_valid,
    y_valid,
    scoring: str = "neg_mean_absolute_error",
    task: str = "clv",
) -> SelectionReport:
    results: list[CandidateResult] = []
    for name, (est, grid) in candidates.items():
        search = run_grid_search(clone(est), grid, X_train, y_train, scoring=scoring)
        pred = search.best_estimator_.predict(X_valid)
        metrics = regression_holdout_metrics(y_valid, pred)
        results.append(
            CandidateResult(
                name=name,
                best_params=search.best_params_,
                cv_mean=float(search.best_score_),
                cv_std=float(
                    search.cv_results_["std_test_score"][search.best_index_]
                ),
                holdout_metrics=metrics,
                estimator=search.best_estimator_,
                search=search,
            )
        )
    selected = min(results, key=lambda c: c.holdout_metrics["mae"])
    return SelectionReport(
        task=task,
        selected_model=selected.name,
        scoring=scoring,
        candidates=results,
        notes=[
            "Temporal holdout used for final metrics.",
            "GridSearchCV + TimeSeriesSplit on training window only.",
            f"Selected by holdout MAE: {selected.name}",
        ],
    )


def save_selection_report(report: SelectionReport, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return path


def metrics_table(report: SelectionReport) -> pd.DataFrame:
    rows = []
    for c in report.candidates:
        row = {
            "model": c.name,
            "selected": c.name == report.selected_model,
            "cv_mean": c.cv_mean,
            "cv_std": c.cv_std,
            "best_params": json.dumps(c.best_params),
        }
        row.update({f"holdout_{k}": v for k, v in c.holdout_metrics.items() if k != "confusion_matrix"})
        rows.append(row)
    return pd.DataFrame(rows)


def plot_roc_pr_calibration(y_true, y_proba, out_dir: Path, prefix: str = "churn") -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    y_true = np.asarray(y_true).astype(int)
    y_proba = np.asarray(y_proba)

    if len(np.unique(y_true)) > 1:
        fpr, tpr, _ = roc_curve(y_true, y_proba)
        fig, ax = plt.subplots(figsize=(5, 4))
        ax.plot(fpr, tpr, label=f"AUC={roc_auc_score(y_true, y_proba):.3f}")
        ax.plot([0, 1], [0, 1], "k--", alpha=0.4)
        ax.set_xlabel("FPR")
        ax.set_ylabel("TPR")
        ax.set_title("ROC curve")
        ax.legend()
        p = out_dir / f"{prefix}_roc.png"
        fig.tight_layout()
        fig.savefig(p, dpi=120)
        plt.close(fig)
        paths["roc"] = p

        prec, rec, _ = precision_recall_curve(y_true, y_proba)
        fig, ax = plt.subplots(figsize=(5, 4))
        ax.plot(rec, prec, label=f"AP={average_precision_score(y_true, y_proba):.3f}")
        ax.set_xlabel("Recall")
        ax.set_ylabel("Precision")
        ax.set_title("Precision-Recall curve")
        ax.legend()
        p = out_dir / f"{prefix}_pr.png"
        fig.tight_layout()
        fig.savefig(p, dpi=120)
        plt.close(fig)
        paths["pr"] = p

        try:
            frac_pos, mean_pred = calibration_curve(y_true, y_proba, n_bins=8, strategy="quantile")
            fig, ax = plt.subplots(figsize=(5, 4))
            ax.plot(mean_pred, frac_pos, "o-", label="model")
            ax.plot([0, 1], [0, 1], "k--", alpha=0.4)
            ax.set_xlabel("Mean predicted probability")
            ax.set_ylabel("Fraction of positives")
            ax.set_title("Calibration curve")
            ax.legend()
            p = out_dir / f"{prefix}_calibration.png"
            fig.tight_layout()
            fig.savefig(p, dpi=120)
            plt.close(fig)
            paths["calibration"] = p
        except Exception:
            pass

    return paths


def plot_cv_train_valid_scores(search: GridSearchCV, out_path: Path, title: str = "CV scores") -> Path:
    """Plot mean train vs validation CV scores across param grid rows."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    res = search.cv_results_
    x = np.arange(len(res["mean_test_score"]))
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(x, res["mean_train_score"], "o-", label="CV train")
    ax.plot(x, res["mean_test_score"], "o-", label="CV valid")
    ax.fill_between(
        x,
        res["mean_test_score"] - res["std_test_score"],
        res["mean_test_score"] + res["std_test_score"],
        alpha=0.15,
    )
    ax.set_xlabel("GridSearch candidate index")
    ax.set_ylabel(search.scoring)
    ax.set_title(title)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    return out_path


def plot_pred_vs_actual(y_true, y_pred, out_path: Path, title: str = "Predicted vs actual") -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.scatter(y_true, y_pred, alpha=0.4, s=12)
    lims = [min(min(y_true), min(y_pred)), max(max(y_true), max(y_pred))]
    ax.plot(lims, lims, "k--", alpha=0.4)
    ax.set_xlabel("Actual")
    ax.set_ylabel("Predicted")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    return out_path


def get_selected(report: SelectionReport) -> CandidateResult:
    for c in report.candidates:
        if c.name == report.selected_model:
            return c
    return report.candidates[0]
