"""Point-in-time correctness for RFM / lapse features."""

import pandas as pd
import pytest

from src.segments import rfm_table, visits_as_of


def _toy_sales():
    rows = [
        # hh 1: visits on day 1 and day 10
        {"household_key": 1, "basket_id": 101, "day": 1, "week_no": 1, "product_id": 1, "quantity": 1, "sales_value": 10.0, "store_id": 1},
        {"household_key": 1, "basket_id": 102, "day": 10, "week_no": 2, "product_id": 1, "quantity": 1, "sales_value": 12.0, "store_id": 1},
        # hh 2: visit on day 20 (future relative to as_of=15)
        {"household_key": 2, "basket_id": 201, "day": 20, "week_no": 3, "product_id": 1, "quantity": 1, "sales_value": 8.0, "store_id": 1},
    ]
    return pd.DataFrame(rows)


def test_visits_as_of_excludes_future():
    sales = _toy_sales()
    v = visits_as_of(sales, as_of_day=15)
    assert set(v["household_key"]) == {1}
    assert v["day"].max() <= 15


def test_rfm_point_in_time_no_future_leak():
    sales = _toy_sales()
    rfm = rfm_table(sales, as_of_day=15)
    assert 2 not in set(rfm["household_key"])
    assert 1 in set(rfm["household_key"])
