import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))
import build_data as b  # noqa: E402


def raw(rows):
    return pd.DataFrame(rows, columns=["Invoice", "StockCode", "Description", "Quantity",
                                       "InvoiceDate", "Price", "Customer ID", "Country"])


def toy():
    t = pd.Timestamp
    return raw([
        # customer 1: Jan, Feb, Apr 2010
        ["1001", "A", "", 2, t("2010-01-05"), 10.0, 1, "United Kingdom"],
        ["1001", "X", "", 1, t("2010-01-05"), 5.0, 1, "United Kingdom"],
        ["1002", "A", "", 1, t("2010-02-10"), 10.0, 1, "United Kingdom"],
        ["1003", "A", "", 3, t("2010-04-01"), 10.0, 1, "United Kingdom"],
        # customer 2: Jan 2010 only
        ["1004", "A", "", 4, t("2010-01-20"), 10.0, 2, "France"],
        # junk the cleaner must drop
        ["C1005", "A", "", -1, t("2010-01-21"), 10.0, 2, "France"],     # cancellation
        ["1006", "POST", "", 1, t("2010-01-21"), 18.0, 2, "France"],     # postage
        ["1007", "A", "", 1, t("2010-01-22"), 0.0, 2, "France"],        # zero price
        ["1008", "A", "", 1, t("2010-01-22"), 10.0, None, "France"],    # guest
    ])


def test_clean_drops_junk():
    df, stats = b.clean(toy())
    assert set(df["invoice"]) == {"1001", "1002", "1003", "1004"}
    assert stats["raw_lines"] == 9
    assert stats["customer_lines"] == 5


def test_orders_and_cohorts():
    df, _ = b.clean(toy())
    orders = b.orders_table(df)
    assert len(orders) == 4
    o = orders.set_index("invoice")
    assert o.loc["1001", "revenue"] == 25
    assert o.loc["1001", "is_new"] and not o.loc["1002", "is_new"]
    assert o.loc["1003", "age"] == 3

    cohorts = b.cohorts(orders)
    jan = cohorts[0]
    assert jan["cohort"] == "2010-01" and jan["size"] == 2
    assert jan["retention"][:4] == [100.0, 50.0, 0.0, 50.0]
    # cumulative revenue per customer: (25 + 40) / 2, then +10/2, then +30/2
    assert jan["ltv"][:4] == [32.5, 37.5, 37.5, 52.5]


def test_monthly_split():
    df, _ = b.clean(toy())
    months = {m["month"]: m for m in b.monthly(b.orders_table(df))}
    assert months["2010-01"]["revenue_new"] == 65
    assert months["2010-01"]["new_customers"] == 2
    assert months["2010-02"]["revenue_returning"] == 10
    assert months["2010-02"]["returning_customers"] == 1


def test_average_curves_weight_by_cohort_size():
    rows = [
        {"size": 999, "retention": [100, 90], "ltv": [1, 1]},   # first cohort, skipped
        {"size": 1, "retention": [100, 10], "ltv": [10, 20]},
        {"size": 3, "retention": [100, 30], "ltv": [30, 40]},
    ]
    assert b.average_retention(rows) == [100.0, 25.0]
    assert b.average_ltv(rows) == [25.0, 35.0]


def test_payback_month():
    assert b.payback_month([100, 200, 300], cac=60, margin=0.3) == 1
    assert b.payback_month([100, 200, 300], cac=100, margin=0.3) is None
