"""Paths, assumed margins, reward params, and guard thresholds.

DISCLAIMER: This demo uses a fictional supermarket ("Fictional Mart").
All gross margins are ASSUMED and illustrative. The transaction data is
public retail data (dunnhumby Complete Journey) and is NOT Ethiopian.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
HOLDOUTS_DIR = ROOT / "data" / "holdouts"
APPROVALS_DB = DATA_PROCESSED / "approvals.db"

TRANSACTION_FILE = "transaction_data.csv"
PRODUCT_FILE = "product.csv"
DEMOGRAPHIC_FILE = "hh_demographic.csv"  # loaded only for exclusion note
CAMPAIGN_TABLE_FILE = "campaign_table.csv"
CAMPAIGN_DESC_FILE = "campaign_desc.csv"
COUPON_FILE = "coupon.csv"
COUPON_REDEMPT_FILE = "coupon_redempt.csv"

REQUIRED_RAW_FILES = (TRANSACTION_FILE, PRODUCT_FILE)

# Demo speed: keep at most this many households (None = full data).
# Full file is ~140MB / 2.5k households; sampling keeps the notebook <2 min.
DEMO_MAX_HOUSEHOLDS = 800
DEMO_SAMPLE_SEED = 42

# ---------------------------------------------------------------------------
# Demo identity
# ---------------------------------------------------------------------------
STORE_NAME = "Fictional Mart"
TENANT_ID = "fictional_mart"
PLATFORM_NAME = "Customer Intelligence Platform"
DISCLAIMER = (
    "Prototype / public-data demo for a fictional supermarket (Fictional Mart). "
    "Margins are assumed / illustrative. "
    "Transaction data is public (dunnhumby Complete Journey), not live partner data. "
    "Campaigns in this dataset are NOT a documented randomised experiment — "
    "do not claim causal uplift from them. Uplift demos use a separate Criteo dataset."
)

# Artifact / feature paths
DATA_FEATURES = ROOT / "data" / "features"
ARTIFACTS = ROOT / "artifacts"
CRITEO_RAW = DATA_RAW / "criteo"

# ---------------------------------------------------------------------------
# Baseline / time windows
# ---------------------------------------------------------------------------
BASELINE_WEEK_START = 1
BASELINE_WEEK_END = 12  # inclusive; first ~12 weeks as pre-launch baseline
WEEKLY_CHANGE_STD_WINDOW = 8  # trailing weeks for change-flag threshold
WEEKLY_CHANGE_STD_MULT = 2.0

# ---------------------------------------------------------------------------
# Assumed department gross margins (illustrative, not real)
# ---------------------------------------------------------------------------
# High-margin: bakery / private-label-ish categories
# Low-margin: staples (oil, etc.)
DEFAULT_MARGIN = 0.15

DEPARTMENT_MARGINS: dict[str, float] = {
    "BAKERY": 0.35,
    "PRODUCE": 0.28,
    "DELI": 0.30,
    "MEAT": 0.22,
    "SEAFOOD": 0.25,
    "DAIRY": 0.18,
    "GROCERY": 0.12,
    "PASTRY": 0.35,
    "NUTRITION": 0.25,
    "FLORAL": 0.40,
    "SPIRITS": 0.30,
    "WINE": 0.28,
    "BEER": 0.25,
    "DRUG GM": 0.20,
    "COSMETICS": 0.35,
    "MISC SALES TRAN": 0.10,
    "MISC. TRANS.": 0.10,
    "KIOSK-GAS": 0.05,
    "AUTOMOTIVE": 0.15,
    "CHEF SHOPPE": 0.25,
    "CNTRAL/BEAUTY CARE": 0.30,
    "HBC": 0.30,
    "HOUSEHOLD": 0.18,
    "PHARMACY RX": 0.10,
    "RESTAURANT": 0.40,
    "SALAD BAR": 0.35,
    "TRAVEL & LEISURE": 0.20,
    "VIDEO": 0.15,
    "PHOTO": 0.20,
    "TOYS": 0.25,
    "MAGAZINE": 0.30,
    "GM MISC": 0.18,
}

# Commodity-level overrides for the "flat reward fails on oil" demo case
COMMODITY_MARGINS: dict[str, float] = {
    "FLUID MILK PRODUCTS": 0.10,
    "SOFT DRINKS": 0.12,
    "BAG SNACKS": 0.30,
    "BREAD": 0.32,
    "BAKED BREAD/BUNS/ROLLS": 0.32,
    "COOKIES/CONES": 0.28,
    "CHEESE": 0.22,
    "BEERS/ALES": 0.25,
    "FROZEN PIZZA": 0.20,
    "CANDY - PACKAGED": 0.35,
    "ORAL HYGIENE PRODUCTS": 0.35,
}

# Explicit low-margin staple used in the guard demo rejection case
LOW_MARGIN_STAPLE_DEPARTMENT = "GROCERY"
LOW_MARGIN_STAPLE_MARGIN = 0.08  # cooking-oil-like staple

# ---------------------------------------------------------------------------
# Default reward / program economics (illustrative)
# ---------------------------------------------------------------------------
DEFAULT_REWARD_RATE = 0.01
DEFAULT_BREAKAGE = 0.20
DEFAULT_FIXED_COST_PER_MEMBER = 20.0  # currency units / member / month
DEFAULT_BASELINE_MONTHLY_SPEND = 4000.0

# ---------------------------------------------------------------------------
# Offer planner / margin guard thresholds
# ---------------------------------------------------------------------------
PLAUSIBLE_LIFT_CEILING = 0.15  # reject if break-even lift required above this
WEEKLY_REWARD_BUDGET = 5000.0  # assumed weekly reward liability budget
MIN_SEGMENT_SIZE = 30
HOLDOUT_FRACTION = 0.20
HOLDOUT_SEED = 42

# Power analysis defaults
POWER_ALPHA = 0.05
POWER_TARGET = 0.80
SPEND_STD_MULT = 1.5  # assume std = 1.5 × mean spend

# Lapse detection
LAPSE_MEDIAN_GAP_MULT = 2.0  # lapsed if days since last visit > k × own median gap
MIN_VISITS_FOR_LAPSE = 3

# RFM
RFM_N_QUANTILES = 5
RFM_SMALL_SEGMENT_N = 30
