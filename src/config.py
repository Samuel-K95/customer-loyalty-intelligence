"""Shim: re-export intelligence.config."""
from intelligence.config import *  # noqa: F401,F403
from intelligence import config as _cfg

# Preserve module-level attribute access used by older notebooks
DISCLAIMER = _cfg.DISCLAIMER
STORE_NAME = _cfg.STORE_NAME
ROOT = _cfg.ROOT
DATA_RAW = _cfg.DATA_RAW
DATA_PROCESSED = _cfg.DATA_PROCESSED
HOLDOUTS_DIR = _cfg.HOLDOUTS_DIR
APPROVALS_DB = _cfg.APPROVALS_DB
BASELINE_WEEK_START = _cfg.BASELINE_WEEK_START
BASELINE_WEEK_END = _cfg.BASELINE_WEEK_END
DEMO_MAX_HOUSEHOLDS = _cfg.DEMO_MAX_HOUSEHOLDS
