"""
Build the dashboard's data file from the Olist orders (Brazil, 2016 to 2018).

1. Download the public dataset from Kaggle once, into data/raw/ (not committed).
2. Leave out cancelled and unavailable orders. Revenue is the price of the goods, without delivery.
3. Roll up: monthly revenue from first and repeat orders, monthly cohorts, revenue per customer
   over time, repeat rate by review score, and a table by state.
4. Write data/dashboard.json, which the page reads.

Run:  python build/build_data.py
"""

from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT_FILE = ROOT / "data" / "dashboard.json"
DATA_URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
FILES = ["olist_orders_dataset", "olist_customers_dataset", "olist_order_items_dataset", "olist_order_reviews_dataset"]

FIRST_MONTH, LAST_MONTH = pd.Period("2017-01"), pd.Period("2018-08")  # the months with full data
LAST_DAY = pd.Timestamp("2018-08-29")   # orders all but stop after this day
MAX_AGE = 12


def download() -> None:
    if all((RAW / f"{f}.csv").exists() for f in FILES):
        return
    RAW.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(DATA_URL) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        for f in FILES:
            (RAW / f"{f}.csv").write_bytes(zf.read(f"{f}.csv"))


def load() -> dict[str, pd.DataFrame]:
    download()
    return {f.split("_")[1] if f != FILES[2] else "items": pd.read_csv(RAW / f"{f}.csv") for f in FILES[:3]} | {
        "reviews": pd.read_csv(RAW / f"{FILES[3]}.csv", usecols=["order_id", "review_score"])}


def orders_table(orders, customers, items, reviews) -> pd.DataFrame:
    """One row per order, with the person who placed it and how many orders they had before it."""
    df = orders[~orders["order_status"].isin(["canceled", "unavailable"])]
    df = df.merge(customers[["customer_id", "customer_unique_id", "customer_state"]], on="customer_id")
    df = df.merge(items.groupby("order_id")["price"].sum().rename("revenue"), on="order_id")
    df = df.merge(reviews.groupby("order_id")["review_score"].mean().rename("score"), on="order_id", how="left")
    df = df.rename(columns={"customer_unique_id": "customer", "customer_state": "state"})
    df["date"] = pd.to_datetime(df["order_purchase_timestamp"])
    df = df.sort_values(["date", "order_id"])
    df["month"] = df["date"].dt.to_period("M")
    df["is_new"] = df.groupby("customer").cumcount().eq(0)
    first = df.groupby("customer")["date"].transform("min")
    df["cohort"] = first.dt.to_period("M")
    df["age"] = (df["month"].dt.year - df["cohort"].dt.year) * 12 + df["month"].dt.month - df["cohort"].dt.month
    df["days"] = (df["date"].dt.normalize() - first.dt.normalize()).dt.days
    return df[["order_id", "customer", "state", "date", "month", "revenue", "score", "is_new", "cohort", "age", "days"]]


def monthly(df) -> list[dict]:
    rows = []
    for m, g in df[(df["month"] >= FIRST_MONTH) & (df["month"] <= LAST_MONTH)].groupby("month"):
        new, ret = g[g["is_new"]], g[~g["is_new"]]
        rows.append({"month": str(m), "revenue_new": round(float(new["revenue"].sum()), 2),
                     "revenue_returning": round(float(ret["revenue"].sum()), 2), "orders": int(len(g)),
                     "new_customers": int(len(new)), "repeat_orders": int(len(ret)),
                     "aov": round(float(g["revenue"].mean()), 2)})
    return rows


def cohorts(df) -> list[dict]:
    """Per month of first order: size, % who ordered in each later month, revenue per customer so far."""
    out = []
    for c, g in df[(df["cohort"] >= FIRST_MONTH) & (df["month"] <= LAST_MONTH)].groupby("cohort"):
        size, ages = int(g["customer"].nunique()), range(min(MAX_AGE, (LAST_MONTH - c).n) + 1)
        active = g.groupby("age")["customer"].nunique()
        rev = g.groupby("age")["revenue"].sum()
        out.append({"cohort": str(c), "size": size,
                    "retention": [round(float(active.get(a, 0)) / size * 100, 2) for a in ages],
                    "ltv": [round(float(rev[rev.index <= a].sum()) / size, 2) for a in ages]})
    return out


def average(rows, field) -> list[float]:
    """Average by month since first order, weighted by cohort size.

    Only cohorts with all 12 later months are used, so every point covers the same people.
    """
    full = [r for r in rows if len(r[field]) == MAX_AGE + 1]
    size = sum(r["size"] for r in full)
    return [round(sum(r[field][a] * r["size"] for r in full) / size, 2) for a in range(MAX_AGE + 1)]


def came_back(df, within=365) -> pd.DataFrame:
    """First orders old enough to watch for `within` days, and whether the person ordered again on a later day."""
    first = df[df["is_new"] & (df["month"] >= FIRST_MONTH) & (df["date"].dt.normalize() + pd.Timedelta(days=within) <= LAST_DAY)]
    again = set(df.loc[df["days"].between(1, within), "customer"])
    return first.assign(back=first["customer"].isin(again))


def period(df, year) -> dict:
    g = df[(df["month"] >= pd.Period(f"{year}-01")) & (df["month"] <= pd.Period(f"{year}-08"))]
    return {"label": f"January to August {year}", "revenue": round(float(g["revenue"].sum()), 2), "orders": int(len(g)),
            "aov": round(float(g["revenue"].mean()), 2), "new_customers": int(g["is_new"].sum()),
            "revenue_share_returning": round(float(g.loc[~g["is_new"], "revenue"].sum() / g["revenue"].sum() * 100), 1)}


def states(df, top=8) -> list[dict]:
    g = df[(df["month"] >= FIRST_MONTH) & (df["month"] <= LAST_MONTH)].groupby("state").agg(
        revenue=("revenue", "sum"), orders=("order_id", "count"), customers=("customer", "nunique"))
    back = came_back(df).groupby("state")["back"].mean() * 100
    g = g.sort_values("revenue", ascending=False).head(top)
    return [{"state": s, "revenue": round(float(r.revenue), 2), "orders": int(r.orders), "customers": int(r.customers),
             "aov": round(float(r.revenue / r.orders), 2), "came_back": round(float(back[s]), 4)} for s, r in g.iterrows()]


def build() -> dict:
    d = load()
    df = orders_table(d["orders"], d["customers"], d["items"], d["reviews"])
    rows, cb = cohorts(df), came_back(df)
    scored = cb.dropna(subset=["score"])
    by_score = scored.groupby(scored["score"].round().astype(int))["back"].agg(["mean", "size"])
    return {
        "meta": {"source": "Brazilian E-Commerce Public Dataset by Olist, Kaggle, CC BY-NC-SA 4.0", "currency": "BRL",
                 "first_month": str(FIRST_MONTH), "last_month": str(LAST_MONTH),
                 "orders": int(len(df)), "customers": int(df["customer"].nunique())},
        "years": [period(df, 2017), period(df, 2018)],
        "came_back": {"customers": int(len(cb)), "share": round(float(cb["back"].mean() * 100), 4)},
        "by_score": [{"score": int(s), "customers": int(r["size"]), "came_back": round(float(r["mean"] * 100), 4)}
                     for s, r in by_score.iterrows()],
        "monthly": monthly(df), "cohorts": rows,
        "avg_ltv": average(rows, "ltv"), "avg_retention": average(rows, "retention"),
        "states": states(df),
    }


def main() -> None:
    data = build()
    OUT_FILE.write_text(json.dumps(data, separators=(",", ":")))
    for k in ("meta", "years", "came_back", "by_score", "avg_ltv", "avg_retention", "states"):
        print(k, json.dumps(data[k]))
    print([(m["month"], m["orders"], m["revenue_new"] + m["revenue_returning"]) for m in data["monthly"]])


if __name__ == "__main__":
    main()
