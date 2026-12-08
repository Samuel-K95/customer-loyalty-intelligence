"""Unit tests for break-even math — exact numbers from PLAN.md §4.2."""

import math

import pytest

from src.breakeven import break_even_lift, evaluate_lift
from src.offers import power_sanity_numbers


S, M, R, B, C = 4000.0, 0.15, 0.01, 0.20, 20.0


def test_lift_10_percent_net():
    res = evaluate_lift(S, M, R, 0.10, B, C)
    assert res.extra_margin == pytest.approx(60.0)
    assert res.reward_cost == pytest.approx(35.2)
    assert res.program_cost == pytest.approx(20.0)
    assert res.net == pytest.approx(4.8)


def test_lift_5_percent_net():
    res = evaluate_lift(S, M, R, 0.05, B, C)
    assert res.extra_margin == pytest.approx(30.0)
    assert res.reward_cost == pytest.approx(33.6)
    assert res.program_cost == pytest.approx(20.0)
    assert res.net == pytest.approx(-23.6)


def test_break_even_lift():
    be = break_even_lift(S, M, R, B, C)
    # (0.01*0.8*4000 + 20) / (0.15*4000 - 0.01*0.8*4000) = 52 / 568 ≈ 0.09155
    assert be == pytest.approx(52 / 568, rel=1e-6)
    assert be == pytest.approx(0.091549, rel=1e-4)


def test_impossible_when_reward_exceeds_margin():
    be = break_even_lift(S=1000, m=0.05, r=0.05, b=0.0, c=0.0)
    assert math.isinf(be)
    res = evaluate_lift(S=1000, m=0.05, r=0.05, L=0.5, b=0.0, c=0.0)
    assert res.impossible is True


def test_invalid_inputs():
    with pytest.raises(ValueError):
        break_even_lift(S=-1, m=0.15, r=0.01, b=0.2, c=20)
    with pytest.raises(ValueError):
        break_even_lift(S=100, m=1.5, r=0.01, b=0.2, c=20)


def test_supplier_funding_lowers_break_even():
    be0 = break_even_lift(S, M, R, B, C, supplier_funded_share=0.0)
    be50 = break_even_lift(S, M, R, B, C, supplier_funded_share=0.5)
    assert be50 < be0


def test_power_sanity_targets():
    # ~14,400 for 5% and ~3,600 for 10% when std = 1.5 × mean
    nums = power_sanity_numbers(mean_spend=100.0)
    assert nums["n_for_5pct_lift"] == pytest.approx(14400, rel=0.05)
    assert nums["n_for_10pct_lift"] == pytest.approx(3600, rel=0.05)
