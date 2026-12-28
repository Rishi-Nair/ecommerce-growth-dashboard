import { test } from "node:test";
import assert from "node:assert/strict";
import { pctChange, paybackMonth, maxCac, sumBetween, formatBRL, monthLabel } from "../js/metrics.js";
import { readFileSync } from "node:fs";

const curve = [100, 150, 200, 250];

test("pctChange", () => {
  assert.equal(pctChange(100, 110), 10);
  assert.equal(pctChange(200, 100), -50);
  assert.equal(pctChange(0, 5), null);
});

test("paybackMonth finds the first month profit covers CAC", () => {
  assert.equal(paybackMonth(curve, 30, 30), 0);   // 100 * 0.3 = 30
  assert.equal(paybackMonth(curve, 31, 30), 1);   // 150 * 0.3 = 45
  assert.equal(paybackMonth(curve, 75, 30), 3);   // 250 * 0.3 = 75
  assert.equal(paybackMonth(curve, 76, 30), null);
});

test("maxCac is cumulative revenue times margin, capped at the curve length", () => {
  assert.equal(maxCac(curve, 50, 0), 50);
  assert.equal(maxCac(curve, 50, 2), 100);
  assert.equal(maxCac(curve, 50, 99), 125);
});

test("sumBetween respects inclusive month bounds", () => {
  const rows = [{ month: "2010-05", n: 1 }, { month: "2010-06", n: 2 }, { month: "2010-11", n: 3 }, { month: "2010-12", n: 4 }];
  assert.equal(sumBetween(rows, "n", "2010-06", "2010-11"), 5);
});

test("formatting", () => {
  assert.equal(formatBRL(8224999.56, { compact: true }), "R$8.22m");
  assert.equal(formatBRL(1234.4), "R$1,234");
  assert.equal(monthLabel("2011-03"), "Mar 2011");
  assert.equal(monthLabel("2011-12", false), "Dec");
});

test("built data file is consistent", () => {
  const d = JSON.parse(readFileSync(new URL("../data/dashboard.json", import.meta.url)));
  assert.equal(d.monthly.length, 20);
  // each year's total equals its months
  for (const [i, y] of ["2017", "2018"].entries()) {
    const total = sumBetween(d.monthly, "revenue_new", `${y}-01`, `${y}-08`) + sumBetween(d.monthly, "revenue_returning", `${y}-01`, `${y}-08`);
    assert.ok(Math.abs(total - d.years[i].revenue) < 1);
  }
  for (let i = 1; i < d.avg_ltv.length; i++) assert.ok(d.avg_ltv[i] >= d.avg_ltv[i - 1]);
  // each month's group is the same size as its first orders
  d.cohorts.forEach((c, i) => {
    assert.equal(c.retention[0], 100);
    assert.equal(c.size, d.monthly[i].new_customers);
  });
});
