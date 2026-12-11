"""Make payloads JSON-serializable (NaN/Inf → None)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def json_safe(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return json_safe(obj.tolist())
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if isinstance(obj, (str, int)):
        return obj
    # pandas NA / NaT scalars
    try:
        if pd.isna(obj):
            return None
    except (ValueError, TypeError):
        pass
    return obj


def records_safe(df: pd.DataFrame | None, n: int | None = None) -> list[dict]:
    if df is None or df.empty:
        return []
    out = df if n is None else df.head(n)
    return json_safe(out.to_dict(orient="records"))
