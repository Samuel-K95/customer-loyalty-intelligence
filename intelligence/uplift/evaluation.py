"""AUUC / Qini evaluation for uplift rankings."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def _cumulative_gain(y: np.ndarray, t: np.ndarray, uplift: np.ndarray):
    order = np.argsort(-uplift)
    y, t = y[order], t[order]
    n = len(y)
    treated_conv = np.cumsum(y * t)
    treated_n = np.cumsum(t)
    control_conv = np.cumsum(y * (1 - t))
    control_n = np.cumsum(1 - t)
    # incremental conversions scaled
    with np.errstate(divide="ignore", invalid="ignore"):
        gain = treated_conv / np.maximum(treated_n, 1) - control_conv / np.maximum(control_n, 1)
        gain = gain * (np.arange(1, n + 1) / n)
    gain = np.nan_to_num(gain)
    return gain


def auuc_qini(y, t, uplift) -> dict:
    y = np.asarray(y).astype(float)
    t = np.asarray(t).astype(float)
    uplift = np.asarray(uplift).astype(float)
    gain = _cumulative_gain(y, t, uplift)
    # random baseline approx linear to end gain
    random = np.linspace(0, gain[-1] if len(gain) else 0, len(gain))
    trap = getattr(np, "trapezoid", None) or np.trapz
    auuc = float(trap(gain) / max(len(gain), 1))
    auuc_random = float(trap(random) / max(len(gain), 1))
    qini = auuc - auuc_random
    # average treatment effect
    ate = float(y[t == 1].mean() - y[t == 0].mean()) if ((t == 1).any() and (t == 0).any()) else None
    return {
        "auuc": auuc,
        "auuc_random": auuc_random,
        "qini": qini,
        "ate": ate,
        "n": int(len(y)),
        "treatment_rate": float(t.mean()),
        "conversion_rate": float(y.mean()),
    }


def plot_qini(y, t, uplift, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    gain = _cumulative_gain(np.asarray(y), np.asarray(t), np.asarray(uplift))
    x = np.linspace(0, 1, len(gain))
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.plot(x, gain, label="model")
    ax.plot(x, np.linspace(0, gain[-1] if len(gain) else 0, len(gain)), "k--", label="random")
    ax.set_xlabel("Fraction targeted")
    ax.set_ylabel("Incremental gain")
    ax.set_title("Qini / uplift curve")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path
