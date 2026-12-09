"""Load and clean dunnhumby Complete Journey CSVs."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from intelligence import config


def _snake_case(name: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(name))
    s = s.replace(" ", "_").replace("-", "_")
    s = re.sub(r"_+", "_", s)
    return s.lower().strip("_")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [_snake_case(c) for c in out.columns]
    return out


def _require_raw_dir() -> Path:
    raw = config.DATA_RAW
    missing = [f for f in config.REQUIRED_RAW_FILES if not (raw / f).exists()]
    if missing:
        raise FileNotFoundError(
            "Missing required data files in data/raw/: "
            + ", ".join(missing)
            + "\nDownload dunnhumby 'The Complete Journey' from Kaggle "
            "(frtgnn/dunnhumby-the-complete-journey) and place the CSVs in data/raw/."
        )
    return raw


def load_transactions(path: Path | None = None) -> pd.DataFrame:
    raw = path or (_require_raw_dir() / config.TRANSACTION_FILE)
    df = normalize_columns(pd.read_csv(raw))
    # Ensure expected columns exist
    required = {
        "household_key",
        "basket_id",
        "day",
        "product_id",
        "quantity",
        "sales_value",
        "store_id",
        "week_no",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"transaction_data missing columns: {sorted(missing)}")
    for col in ("household_key", "basket_id", "day", "product_id", "store_id", "week_no"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ("quantity", "sales_value"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def load_products(path: Path | None = None) -> pd.DataFrame:
    raw = path or (_require_raw_dir() / config.PRODUCT_FILE)
    df = normalize_columns(pd.read_csv(raw))
    required = {"product_id", "department", "commodity_desc"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"product missing columns: {sorted(missing)}")
    df["product_id"] = pd.to_numeric(df["product_id"], errors="coerce")
    df["department"] = df["department"].astype(str).str.strip()
    df["commodity_desc"] = df["commodity_desc"].astype(str).str.strip()
    return df


def load_optional(filename: str) -> pd.DataFrame | None:
    path = config.DATA_RAW / filename
    if not path.exists():
        return None
    return normalize_columns(pd.read_csv(path))


def attach_products(
    transactions: pd.DataFrame, products: pd.DataFrame
) -> pd.DataFrame:
    cols = ["product_id", "department", "commodity_desc"]
    if "brand" in products.columns:
        cols.append("brand")
    if "sub_commodity_desc" in products.columns:
        cols.append("sub_commodity_desc")
    return transactions.merge(products[cols], on="product_id", how="left")


def sample_households(
    transactions: pd.DataFrame,
    n: int | None = config.DEMO_MAX_HOUSEHOLDS,
    seed: int = config.DEMO_SAMPLE_SEED,
) -> pd.DataFrame:
    """Optionally restrict to N households for a fast demo run."""
    if n is None:
        return transactions
    keys = transactions["household_key"].dropna().unique()
    if len(keys) <= n:
        return transactions
    rng = __import__("numpy").random.default_rng(seed)
    keep = set(rng.choice(keys, size=n, replace=False))
    return transactions[transactions["household_key"].isin(keep)].copy()


def load_all(max_households: int | None = config.DEMO_MAX_HOUSEHOLDS) -> dict[str, pd.DataFrame]:
    """Load core tables. Fails clearly if raw files are missing."""
    _require_raw_dir()
    tx = sample_households(load_transactions(), n=max_households)
    products = load_products()
    joined = attach_products(tx, products)
    # Prototype tenant scope + stable customer_id alias for the platform schema
    joined = joined.copy()
    joined["tenant_id"] = config.TENANT_ID
    joined["customer_id"] = joined["household_key"]
    tx = tx.copy()
    tx["tenant_id"] = config.TENANT_ID
    tx["customer_id"] = tx["household_key"]
    out: dict[str, pd.DataFrame] = {
        "transactions": tx,
        "products": products,
        "sales": joined,
    }
    demo = load_optional(config.DEMOGRAPHIC_FILE)
    if demo is not None:
        out["hh_demographic"] = demo  # available but NOT used for segmentation
    for key, fname in (
        ("campaign_table", config.CAMPAIGN_TABLE_FILE),
        ("campaign_desc", config.CAMPAIGN_DESC_FILE),
        ("coupon", config.COUPON_FILE),
        ("coupon_redempt", config.COUPON_REDEMPT_FILE),
    ):
        optional = load_optional(fname)
        if optional is not None:
            out[key] = optional
    return out
