"""Human approval log: Approve / Edit / Reject. SQLite-backed."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from intelligence import config
from intelligence.optimization.offers import margin_guard


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or config.APPROVALS_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            recommendation_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            editor_changes TEXT,
            reason TEXT,
            guard_passed INTEGER,
            guard_reasons TEXT,
            payload TEXT,
            sent_simulated INTEGER DEFAULT 0
        )
        """
    )
    conn.commit()
    return conn


def log_decision(
    recommendation_id: str,
    decision: str,
    recommendation: dict,
    reason: str = "",
    editor_changes: dict | None = None,
    guard_passed: bool | None = None,
    guard_reasons: list[str] | None = None,
    sent_simulated: bool = False,
    db_path: Path | None = None,
) -> int:
    decision = decision.strip().title()
    if decision not in {"Approve", "Edit", "Reject"}:
        raise ValueError("decision must be Approve, Edit, or Reject")
    if decision == "Reject" and not reason:
        raise ValueError("Reject requires a reason")

    conn = _connect(db_path)
    cur = conn.execute(
        """
        INSERT INTO decisions
        (ts, recommendation_id, decision, editor_changes, reason,
         guard_passed, guard_reasons, payload, sent_simulated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now(timezone.utc).isoformat(),
            recommendation_id,
            decision,
            json.dumps(editor_changes or {}),
            reason,
            None if guard_passed is None else int(guard_passed),
            json.dumps(guard_reasons or []),
            json.dumps(recommendation, default=str),
            int(sent_simulated),
        ),
    )
    conn.commit()
    row_id = int(cur.lastrowid)
    conn.close()
    return row_id


def apply_edit_and_recheck(
    recommendation: dict,
    edits: dict[str, Any],
    weekly_budget: float = config.WEEKLY_REWARD_BUDGET,
) -> tuple[dict, dict]:
    """Apply edits (e.g. reward_rate) and re-run the margin guard."""
    updated = dict(recommendation)
    updated.update(edits)
    reward_rate = float(updated["reward_rate"])
    margin = float(
        updated.get("margin")
        or recommendation.get("margin")
        or config.DEFAULT_MARGIN
    )
    # Prefer explicit margin on rec; else keep department assumed default
    if "margin" not in updated:
        from intelligence.optimization.offers import department_margin

        margin = department_margin(updated.get("department", "GROCERY"))
        updated["margin"] = margin

    be = updated.get("break_even_lift")
    if be is None:
        be = float("inf")
    projected = float(updated.get("projected_weekly_cost") or 0.0)
    # rescale cost roughly if reward rate changed
    if "reward_rate" in edits and recommendation.get("reward_rate"):
        old_r = float(recommendation["reward_rate"])
        if old_r > 0:
            projected = projected * (reward_rate / old_r)
            updated["projected_weekly_cost"] = round(projected, 2)

    segment_size = int(updated.get("eligible_households") or 0)
    guard = margin_guard(
        reward_rate=reward_rate,
        margin=margin,
        break_even_L=float(be) if be is not None else float("inf"),
        projected_reward_liability=projected,
        segment_size=segment_size,
        weekly_budget=weekly_budget,
    )
    updated["guard_passed"] = guard.passed
    updated["guard_reasons"] = list(guard.reasons)
    updated["reward_rate"] = reward_rate
    return updated, guard.to_dict()


def decide(
    recommendation: dict,
    decision: str,
    reason: str = "",
    edits: dict | None = None,
    db_path: Path | None = None,
) -> dict:
    """Full Approve / Edit / Reject flow with logging.

    Nothing is 'sent' before approval — Approve simulates send with a log line.
    """
    rec_id = recommendation["recommendation_id"]
    decision_norm = decision.strip().title()
    payload = dict(recommendation)
    guard_passed = recommendation.get("guard_passed")
    guard_reasons = recommendation.get("guard_reasons")
    sent = False

    if decision_norm == "Edit":
        if not edits:
            raise ValueError("Edit requires an edits dict")
        payload, guard_info = apply_edit_and_recheck(recommendation, edits)
        guard_passed = guard_info["passed"]
        guard_reasons = guard_info["reasons"]
        log_decision(
            rec_id,
            "Edit",
            payload,
            reason=reason or "edited",
            editor_changes=edits,
            guard_passed=guard_passed,
            guard_reasons=guard_reasons,
            sent_simulated=False,
            db_path=db_path,
        )
        return {
            "status": "edited",
            "recommendation": payload,
            "guard": guard_info,
            "sent": False,
            "message": "Edit applied; margin guard re-run. Approve separately to send.",
        }

    if decision_norm == "Reject":
        log_decision(
            rec_id,
            "Reject",
            payload,
            reason=reason,
            guard_passed=guard_passed,
            guard_reasons=guard_reasons,
            sent_simulated=False,
            db_path=db_path,
        )
        return {
            "status": "rejected",
            "recommendation": payload,
            "sent": False,
            "message": f"Rejected: {reason}",
        }

    # Approve
    if not payload.get("guard_passed", False):
        return {
            "status": "blocked",
            "recommendation": payload,
            "sent": False,
            "message": "Cannot approve: margin guard has not passed. Edit or Reject.",
        }

    sent = True
    log_decision(
        rec_id,
        "Approve",
        payload,
        reason=reason or "approved",
        guard_passed=True,
        guard_reasons=[],
        sent_simulated=True,
        db_path=db_path,
    )
    return {
        "status": "approved",
        "recommendation": payload,
        "sent": True,
        "message": f"[SIMULATED SEND] Offer {rec_id} released to treated households.",
    }


def decision_history(db_path: Path | None = None, limit: int = 50) -> list[dict]:
    conn = _connect(db_path)
    rows = conn.execute(
        "SELECT * FROM decisions ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
