import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))
import build_data as b  # noqa: E402


@pytest.fixture
def df():
    # Ana orders in January, twice in one day, then in March. Bia orders once. Caio cancels.
    rows = [("o1", "c1", "delivered", "2017-01-05 10:00"), ("o2", "c2", "delivered", "2017-01-05 18:00"),
            ("o3", "c3", "delivered", "2017-03-01 09:00"), ("o4", "c4", "shipped", "2017-01-20 12:00"),
            ("o5", "c5", "canceled", "2017-01-21 12:00")]
    orders = pd.DataFrame(rows, columns=["order_id", "customer_id", "order_status", "order_purchase_timestamp"])
    customers = pd.DataFrame({"customer_id": ["c1", "c2", "c3", "c4", "c5"],
                              "customer_unique_id": ["ana", "ana", "ana", "bia", "caio"], "customer_state": "SP"})
    items = pd.DataFrame({"order_id": ["o1", "o1", "o2", "o3", "o4", "o5"], "price": [10.0, 5.0, 5.0, 20.0, 40.0, 99.0]})
    reviews = pd.DataFrame({"order_id": ["o1", "o4"], "review_score": [5, 1]})
    return b.orders_table(orders, customers, items, reviews)


def test_orders(df):
    o = df.set_index("order_id")
    assert "o5" not in o.index                      # cancelled
    assert o.loc["o1", "revenue"] == 15             # two items
    assert list(o["is_new"]) == [True, False, True, False]
    assert o.loc["o3", "age"] == 2


def test_cohort(df):
    c = b.cohorts(df)[0]
    assert c["size"] == 2
    assert c["retention"][:3] == [100.0, 0.0, 50.0]
    assert c["ltv"][:3] == [30.0, 30.0, 40.0]       # (15 + 5 + 40) / 2, then + 20 / 2


def test_monthly(df):
    jan = b.monthly(df)[0]
    assert (jan["revenue_new"], jan["revenue_returning"], jan["new_customers"], jan["repeat_orders"]) == (55, 5, 2, 1)


def test_came_back_ignores_same_day(df):
    cb = b.came_back(df).set_index("customer")["back"]
    assert cb["ana"] and not cb["bia"]
    assert not b.came_back(df, within=30).set_index("customer")["back"]["ana"]


def test_average_uses_full_cohorts_only():
    n = b.MAX_AGE + 1
    rows = [{"size": 1, "ltv": [10] * n}, {"size": 3, "ltv": [30] * n}, {"size": 99, "ltv": [1]}]
    assert b.average(rows, "ltv") == [25.0] * n
