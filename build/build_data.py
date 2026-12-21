"""
Build the dashboard's data file from the UCI Online Retail II dataset.

Pipeline:
  1. Download (once) the raw transactions: about 1.07 million invoice lines,
     December 2009 to December 2011, from a UK online gift retailer.
  2. Clean: drop cancellations, returns, zero prices, non-product lines
     (postage, fees, adjustments) and lines without a customer ID.
  3. Aggregate to what the dashboard needs: monthly KPIs split into new and
     returning customers, monthly cohort retention, cumulative revenue per
     customer (lifetime value curve) and a country table.
  4. Write data/dashboard.json, which the web page reads. The page itself does
     no heavy lifting, so it loads instantly on GitHub Pages.

Run:  python build/build_data.py
"""

from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_FILE = DATA_DIR / "online_retail_II.xlsx"
CACHE = DATA_DIR / "transactions.pkl"
OUT_FILE = DATA_DIR / "dashboard.json"
DATA_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"

# Stock codes that are not products (postage, fees, manual adjustments ...).
NON_PRODUCT = {
    "POST", "DOT", "M", "BANK CHARGES", "AMAZONFEE", "ADJUST", "ADJUST2",
    "TEST001", "TEST002", "C2", "D", "CRUK", "PADS", "B", "S", "m", "GIFT",
}
FIRST_MONTH = "2009-12"
LAST_MONTH = "2011-11"   # December 2011 stops on the 9th, so it is left out
MAX_AGE = 12             # months of retention / LTV to show


def download_data() -> None:
    if RAW_FILE.exists():
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading dataset from {DATA_URL} ...")
    with urllib.request.urlopen(DATA_URL) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".xlsx"))
        RAW_FILE.write_bytes(zf.read(name))


def load_raw() -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_pickle(CACHE)
    print("Reading the Excel file (takes about a minute the first time) ...")
    sheets = pd.read_excel(RAW_FILE, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    df = pd.concat(sheets.values(), ignore_index=True)
    df.to_pickle(CACHE)
    return df


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    stats = {"raw_lines": int(len(df))}
    df = df.rename(columns={"Customer ID": "customer", "InvoiceDate": "date",
                            "Invoice": "invoice", "StockCode": "stock_code",
                            "Quantity": "qty", "Price": "price", "Country": "country"})
    df = df[~df["invoice"].astype(str).str.startswith("C")]
    df = df[(df["qty"] > 0) & (df["price"] > 0)]
    df = df[~df["stock_code"].astype(str).str.upper().isin({c.upper() for c in NON_PRODUCT})]
    df = df.drop_duplicates()
    stats["valid_lines"] = int(len(df))
    stats["revenue_all"] = float((df["qty"] * df["price"]).sum())
    df = df.dropna(subset=["customer"])
    df["customer"] = df["customer"].astype(int)
    df["revenue"] = df["qty"] * df["price"]
    df["month"] = df["date"].dt.to_period("M")
    df = df[(df["month"] >= pd.Period(FIRST_MONTH)) & (df["month"] <= pd.Period(LAST_MONTH))]
    stats["customer_lines"] = int(len(df))
    stats["share_revenue_with_customer"] = float(df["revenue"].sum() / stats["revenue_all"])
    return df, stats


def orders_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per order (invoice) with its customer, month, revenue and cohort."""
    orders = (df.groupby("invoice")
              .agg(customer=("customer", "first"), date=("date", "min"),
                   month=("month", "first"), revenue=("revenue", "sum"),
                   country=("country", "first"))
              .reset_index())
    first = orders.groupby("customer")["month"].min().rename("cohort")
    orders = orders.join(first, on="customer")
    orders["age"] = (orders["month"] - orders["cohort"]).apply(lambda d: d.n)
    orders["is_new"] = orders["age"].eq(0)
    return orders


def monthly(orders: pd.DataFrame) -> list[dict]:
    rows = []
    for m, g in orders.groupby("month"):
        new = g[g["is_new"]]
        ret = g[~g["is_new"]]
        rows.append({
            "month": str(m),
            "revenue_new": round(float(new["revenue"].sum()), 2),
            "revenue_returning": round(float(ret["revenue"].sum()), 2),
            "orders": int(len(g)),
            "customers": int(g["customer"].nunique()),
            "new_customers": int(new["customer"].nunique()),
            "returning_customers": int(ret["customer"].nunique()),
            "aov": round(float(g["revenue"].mean()), 2),
        })
    return rows


def cohorts(orders: pd.DataFrame) -> list[dict]:
    """Per monthly cohort: size, % active and cumulative revenue per customer by month of age."""
    last = pd.Period(LAST_MONTH)
    out = []
    for c, g in orders.groupby("cohort"):
        size = int(g["customer"].nunique())
        max_age = min(MAX_AGE, (last - c).n)
        active = g.groupby("age")["customer"].nunique()
        rev = g.groupby("age")["revenue"].sum()
        out.append({
            "cohort": str(c),
            "size": size,
            "retention": [round(float(active.get(a, 0)) / size * 100, 1) for a in range(max_age + 1)],
            "ltv": [round(float(rev[rev.index <= a].sum()) / size, 2) for a in range(max_age + 1)],
        })
    return out


def average_ltv(cohort_rows: list[dict], skip_first: bool = True) -> list[float]:
    """Size-weighted average cumulative revenue per customer, by month since first order.

    The first cohort (December 2009) is skipped by default: the data starts that
    month, so it holds every existing customer, not just new ones.
    """
    rows = cohort_rows[1:] if skip_first else cohort_rows
    curve = []
    for a in range(MAX_AGE + 1):
        have = [r for r in rows if len(r["ltv"]) > a]
        if not have:
            break
        w = sum(r["size"] for r in have)
        curve.append(round(sum(r["ltv"][a] * r["size"] for r in have) / w, 2))
    return curve


def average_retention(cohort_rows: list[dict], skip_first: bool = True) -> list[float]:
    rows = cohort_rows[1:] if skip_first else cohort_rows
    curve = []
    for a in range(MAX_AGE + 1):
        have = [r for r in rows if len(r["retention"]) > a]
        if not have:
            break
        w = sum(r["size"] for r in have)
        curve.append(round(sum(r["retention"][a] * r["size"] for r in have) / w, 1))
    return curve


def payback_month(ltv_curve: list[float], cac: float, margin: float) -> int | None:
    """First month (0 = the first order) when gross profit per customer covers CAC."""
    for month, revenue in enumerate(ltv_curve):
        if revenue * margin >= cac:
            return month
    return None


def countries(orders: pd.DataFrame, top: int = 8) -> list[dict]:
    g = orders.groupby("country").agg(revenue=("revenue", "sum"), orders=("invoice", "count"),
                                      customers=("customer", "nunique"))
    repeat = (orders.groupby(["country", "customer"]).size() > 1).groupby("country").mean()
    g["repeat_rate"] = repeat * 100
    g["aov"] = g["revenue"] / g["orders"]
    g = g.sort_values("revenue", ascending=False).head(top)
    return [{"country": c, "revenue": round(float(r.revenue), 2), "orders": int(r.orders),
             "customers": int(r.customers), "aov": round(float(r.aov), 2),
             "repeat_rate": round(float(r.repeat_rate), 1)} for c, r in g.iterrows()]


def year_kpis(orders: pd.DataFrame) -> list[dict]:
    """KPIs for the two 12-month years in the data (Dec-Nov)."""
    out = []
    for label, start, end in (("Dec 2009 - Nov 2010", "2009-12", "2010-11"),
                              ("Dec 2010 - Nov 2011", "2010-12", "2011-11")):
        g = orders[(orders["month"] >= pd.Period(start)) & (orders["month"] <= pd.Period(end))]
        per_cust = g.groupby("customer").size()
        out.append({
            "label": label,
            "revenue": round(float(g["revenue"].sum()), 2),
            "orders": int(len(g)),
            "customers": int(g["customer"].nunique()),
            "aov": round(float(g["revenue"].mean()), 2),
            "repeat_rate": round(float((per_cust > 1).mean() * 100), 1),
            "new_customers": int(g.loc[g["is_new"], "customer"].nunique()),
            "revenue_share_returning": round(float(g.loc[~g["is_new"], "revenue"].sum()
                                                   / g["revenue"].sum() * 100), 1),
        })
    return out


def build() -> dict:
    download_data()
    df, stats = clean(load_raw())
    orders = orders_table(df)
    cohort_rows = cohorts(orders)
    return {
        "meta": {
            "source": "UCI Online Retail II (Chen, 2019), CC BY 4.0",
            "first_month": FIRST_MONTH, "last_month": LAST_MONTH,
            "currency": "GBP",
            "orders": int(len(orders)), "customers": int(orders["customer"].nunique()),
            **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in stats.items()},
        },
        "years": year_kpis(orders),
        "monthly": monthly(orders),
        "cohorts": cohort_rows,
        "avg_ltv": average_ltv(cohort_rows),
        "avg_retention": average_retention(cohort_rows),
        "countries": countries(orders),
    }


def main() -> None:
    data = build()
    OUT_FILE.write_text(json.dumps(data, separators=(",", ":")))
    print(f"Wrote {OUT_FILE} ({OUT_FILE.stat().st_size / 1024:.0f} KB)")
    print(json.dumps(data["meta"], indent=1))
    for y in data["years"]:
        print(y)
    print("avg LTV:", data["avg_ltv"])
    print("avg retention:", data["avg_retention"])
    for c in data["countries"]:
        print(c)


if __name__ == "__main__":
    main()
