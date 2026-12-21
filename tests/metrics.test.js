import { test } from "node:test";
import assert from "node:assert/strict";
import { pctChange, paybackMonth, maxCac, sumBetween, formatGBP, monthLabel } from "../js/metrics.js";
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
  assert.equal(formatGBP(8224999.56, { compact: true }), "£8.22m");
  assert.equal(formatGBP(1234.4), "£1,234");
  assert.equal(monthLabel("2011-03"), "Mar 2011");
  assert.equal(monthLabel("2011-12", false), "Dec");
});

test("built data file is consistent", () => {
  const d = JSON.parse(readFileSync(new URL("../data/dashboard.json", import.meta.url)));
  assert.equal(d.monthly.length, 24);
  assert.equal(d.years.length, 2);
  // the two yearly revenue totals equal the monthly totals
  const total = d.monthly.reduce((s, r) => s + r.revenue_new + r.revenue_returning, 0);
  assert.ok(Math.abs(total - (d.years[0].revenue + d.years[1].revenue)) < 5);
  // LTV can only go up, retention month 0 is 100%
  for (let i = 1; i < d.avg_ltv.length; i++) assert.ok(d.avg_ltv[i] >= d.avg_ltv[i - 1]);
  for (const c of d.cohorts) assert.equal(c.retention[0], 100);
  // cohort sizes add up to all customers
  assert.equal(d.cohorts.reduce((s, c) => s + c.size, 0), d.meta.customers);
});
