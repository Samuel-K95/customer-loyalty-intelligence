"""Streamlit app — Fictional Mart Margin-Safe Loyalty Copilot.

DISCLAIMER: Fictional supermarket. Margins assumed. Data is not Ethiopian.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import config
from src.approvals import decide, decision_history
from src.breakeven import (
    break_even_lift,
    department_break_even_table,
    evaluate_lift,
    sensitivity_table,
)
from src.kpis import (
    baseline_kpis,
    build_visits,
    visit_funnel,
    week_over_week,
    weekly_kpis,
    weekly_return_rate,
)
from src.load import load_all
from src.offers import plan_offer
from src.quality import build_quality_scorecard
from src.recommend import build_recommendation, render_brief
from src.segments import lapse_flags, rfm_table, segment_summary

st.set_page_config(page_title="Fictional Mart Loyalty Copilot", layout="wide")


@st.cache_data(show_spinner="Loading sales data…")
def _load():
    data = load_all()
    return data["sales"]


def page_disclaimer():
    st.info(config.DISCLAIMER)


def page_baseline():
    st.header("Baseline & data quality")
    page_disclaimer()
    sales = _load()
    scorecard = build_quality_scorecard(sales)
    st.subheader("Data quality scorecard")
    st.dataframe(scorecard, use_container_width=True)

    base = baseline_kpis(sales)
    st.subheader(
        f"Baseline KPIs (weeks {base['week_start']}–{base['week_end']})"
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Avg weekly sales", f"{base['avg_weekly_sales']:,.0f}")
    c2.metric("Avg basket", f"{base['avg_basket_value']:,.2f}")
    c3.metric("Avg weekly visits", f"{base['avg_weekly_visits']:,.0f}")
    c4.metric("Households", f"{base['n_households']:,}")

    weekly = weekly_kpis(sales)
    st.subheader("Weekly sales & basket value")
    chart = weekly.set_index("week_no")[["weekly_sales", "avg_basket_value"]]
    st.line_chart(chart)
    st.caption(
        f"Baseline window weeks {config.BASELINE_WEEK_START}–{config.BASELINE_WEEK_END} "
        "(use notebook chart for shaded region)."
    )
    st.subheader("Department mix (baseline window)")
    st.dataframe(base["department_mix"].head(15), use_container_width=True)


def page_breakeven():
    st.header("Break-even calculator")
    page_disclaimer()
    S = st.slider("Baseline monthly spend S", 500, 10000, 4000, 100)
    m = st.slider("Gross margin m", 0.05, 0.50, 0.15, 0.01)
    r = st.slider("Reward rate r", 0.0, 0.10, 0.01, 0.005)
    b = st.slider("Breakage b", 0.0, 0.50, 0.20, 0.05)
    c = st.slider("Fixed cost c / member / month", 0, 100, 20, 1)
    sf = st.slider("Supplier-funded share", 0.0, 1.0, 0.0, 0.05)
    L = st.slider("Assumed lift L", 0.0, 0.30, 0.10, 0.01)

    res = evaluate_lift(S, m, r, L, b, c, sf)
    be = break_even_lift(S, m, r, b, c, sf)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Extra margin", f"{res.extra_margin:,.1f}")
    c2.metric("Reward cost", f"{res.reward_cost:,.1f}")
    c3.metric("Net", f"{res.net:,.1f}")
    c4.metric("Break-even L", "∞" if res.impossible else f"{be:.2%}")
    st.write(res.message)

    st.subheader("Sensitivity: break-even lift (reward rate × margin)")
    sens = sensitivity_table(S, b, c, supplier_funded_share=sf)
    pivot = sens.pivot(index="margin", columns="reward_rate", values="break_even_lift")
    st.dataframe(pivot.style.format("{:.1%}", na_rep="∞"), use_container_width=True)

    st.subheader("Department view (assumed margins)")
    dept = department_break_even_table(S, r, b, c, supplier_funded_share=sf)
    st.dataframe(dept, use_container_width=True)
    st.caption(
        "Flat rewards on low-margin staples need implausible lift — or lose money."
    )


def page_weekly():
    st.header("Weekly review")
    page_disclaimer()
    sales = _load()
    weekly = weekly_kpis(sales)
    max_week = int(weekly["week_no"].max())
    this_week = st.slider("Review week", 13, max_week, min(20, max_week))
    wow = week_over_week(weekly, this_week)
    st.subheader(f"Week {this_week} vs week {this_week - 1}")
    st.dataframe(wow, use_container_width=True)

    visits = build_visits(sales)
    st.subheader("Visit funnel (cumulative)")
    st.dataframe(visit_funnel(visits, this_week), use_container_width=True)
    st.subheader("Weekly return rate")
    st.line_chart(
        weekly_return_rate(visits).set_index("week_no")[["return_rate"]]
    )

    as_of_day = int(sales.loc[sales["week_no"] <= this_week, "day"].max())
    st.subheader(f"RFM segments as of day {as_of_day}")
    rfm = rfm_table(sales, as_of_day)
    st.dataframe(segment_summary(rfm), use_container_width=True)
    st.caption(
        "Churn is never observed in grocery. Lapse is relative to each "
        "household's own median visit gap."
    )
    lapses = lapse_flags(sales, as_of_day)
    st.metric("Lapsed households", int(lapses["lapsed"].sum()))
    st.dataframe(lapses[lapses["lapsed"]].head(25), use_container_width=True)


def page_recommendations():
    st.header("Recommendation queue")
    page_disclaimer()
    sales = _load()
    weekly = weekly_kpis(sales)
    max_week = int(weekly["week_no"].max())
    this_week = st.slider("As-of week", 13, max_week, min(20, max_week), key="rec_week")
    as_of_day = int(sales.loc[sales["week_no"] <= this_week, "day"].max())
    rfm = rfm_table(sales, as_of_day)

    segments = sorted(rfm["segment"].unique())
    segment = st.selectbox("Segment", segments, index=segments.index("At risk") if "At risk" in segments else 0)
    department = st.selectbox(
        "Department",
        ["BAKERY", "GROCERY", "PRODUCE", "DAIRY", "MEAT"],
        index=0,
    )
    reward_rate = st.slider("Reward rate", 0.005, 0.05, 0.01, 0.005)
    use_bad = st.checkbox(
        "Demo rejection case: 5% reward on low-margin staple (8% margin)",
        value=False,
    )
    if use_bad:
        department = "STAPLE_OIL_LIKE"
        reward_rate = 0.05

    offer = plan_offer(
        rfm, sales, segment, department, reward_rate, as_of_week=this_week
    )
    base = baseline_kpis(sales)
    wow = week_over_week(weekly, this_week)
    wow_summary = {
        "sales_pct_change": round(float(wow.loc[wow["metric"] == "weekly_sales", "pct_change"].iloc[0]), 4),
        "visits_pct_change": round(float(wow.loc[wow["metric"] == "weekly_visits", "pct_change"].iloc[0]), 4),
    }
    baseline_summary = {
        "week_start": base["week_start"],
        "week_end": base["week_end"],
        "avg_weekly_sales": round(base["avg_weekly_sales"], 2),
        "avg_basket_value": round(base["avg_basket_value"], 2),
    }
    lapses = lapse_flags(sales, as_of_day)
    rec = build_recommendation(
        "REC-STREAMLIT-1",
        offer,
        wow_summary=wow_summary,
        baseline_summary=baseline_summary,
        lapse_count=int(lapses["lapsed"].sum()),
    )
    # attach margin for edit re-check
    rec["margin"] = offer.margin

    st.subheader("Draft brief")
    st.code(render_brief(rec), language="markdown")

    st.subheader("Decision")
    reason = st.text_input("Reason (required for Reject)")
    edit_rate = st.number_input(
        "Edit: new reward rate",
        min_value=0.0,
        max_value=0.2,
        value=float(reward_rate),
        step=0.005,
        format="%.3f",
    )
    c1, c2, c3 = st.columns(3)
    if c1.button("Approve"):
        st.write(decide(rec, "Approve"))
    if c2.button("Edit"):
        st.write(decide(rec, "Edit", edits={"reward_rate": float(edit_rate)}, reason=reason or "rate edit"))
    if c3.button("Reject"):
        try:
            st.write(decide(rec, "Reject", reason=reason))
        except ValueError as e:
            st.error(str(e))

    st.subheader("Decision history")
    hist = decision_history(limit=20)
    if hist:
        st.dataframe(pd.DataFrame(hist), use_container_width=True)
    else:
        st.caption("No decisions logged yet.")


def main():
    st.sidebar.title(config.STORE_NAME)
    st.sidebar.caption("Margin-Safe Loyalty Copilot")
    page = st.sidebar.radio(
        "Page",
        [
            "Baseline & data quality",
            "Break-even calculator",
            "Weekly review",
            "Recommendation queue",
        ],
    )
    if page == "Baseline & data quality":
        page_baseline()
    elif page == "Break-even calculator":
        page_breakeven()
    elif page == "Weekly review":
        page_weekly()
    else:
        page_recommendations()


if __name__ == "__main__":
    main()
