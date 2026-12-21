import { pctChange, paybackMonth, maxCac, sumBetween, formatGBP, monthLabel } from "./metrics.js";

const NS = "http://www.w3.org/2000/svg";
const tip = document.getElementById("tooltip");

function el(tag, attrs = {}, parent) {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
}

function showTip(evt, html) {
  tip.innerHTML = html;
  tip.classList.add("show");
  const pad = 14;
  const { innerWidth: w } = window;
  const r = tip.getBoundingClientRect();
  let x = evt.clientX + pad;
  if (x + r.width > w - 8) x = evt.clientX - r.width - pad;
  tip.style.left = `${x}px`;
  tip.style.top = `${evt.clientY + pad}px`;
}
function hideTip() { tip.classList.remove("show"); }

function niceMax(v) {
  const p = 10 ** Math.floor(Math.log10(v));
  return Math.ceil(v / p) * p;
}

// ---------------------------------------------------------------- headline + KPIs

function deltaHtml(change, { goodWhenUp = true, unit = "%" } = {}) {
  if (change === null) return "";
  const up = change >= 0;
  const cls = (up === goodWhenUp) ? "up" : "down";
  const arrow = up ? "▲" : "▼";
  return `<span class="${cls}">${arrow} ${Math.abs(change).toFixed(1)}${unit}</span>`;
}

function renderKpis(d) {
  const [y1, y2] = d.years;
  // Like-for-like new customers: June-November of each year, six or more months after the data starts.
  const new1 = sumBetween(d.monthly, "new_customers", "2010-06", "2010-11");
  const new2 = sumBetween(d.monthly, "new_customers", "2011-06", "2011-11");
  const tiles = [
    ["Revenue", formatGBP(y2.revenue, { compact: true }), deltaHtml(pctChange(y1.revenue, y2.revenue)) + " vs year 1"],
    ["Orders", y2.orders.toLocaleString("en-GB"), deltaHtml(pctChange(y1.orders, y2.orders)) + " vs year 1"],
    ["Average order", formatGBP(y2.aov), deltaHtml(pctChange(y1.aov, y2.aov)) + " vs year 1"],
    ["New customers, Jun–Nov", new2.toLocaleString("en-GB"), deltaHtml(pctChange(new1, new2)) + ` vs ${new1.toLocaleString("en-GB")}`],
    ["Revenue from returning customers", `${y2.revenue_share_returning.toFixed(0)}%`, `year 1: ${y1.revenue_share_returning.toFixed(0)}%`],
    ["New customers who order again next month", `${d.avg_retention[1].toFixed(0)}%`, "average, 2010–11 cohorts"],
  ];
  document.getElementById("kpis").innerHTML = tiles.map(([label, value, delta]) =>
    `<div class="kpi"><div class="label">${label}</div><div class="value">${value}</div><div class="delta">${delta}</div></div>`
  ).join("");
  document.querySelector("#kpis").insertAdjacentHTML("afterbegin", "");

  const revChange = pctChange(y1.revenue, y2.revenue);
  const newChange = pctChange(new1, new2);
  document.getElementById("headline").innerHTML =
    `Revenue held flat (${revChange >= 0 ? "+" : ""}${revChange.toFixed(1)}%) in the second year, but only because existing customers kept buying: ` +
    `they brought in <b>${y2.revenue_share_returning.toFixed(0)}%</b> of revenue, while new customers fell by <b>${Math.abs(newChange).toFixed(0)}%</b> ` +
    `on a like-for-like June–November basis. Without more new customers, growth stalls as existing ones drift away.`;
}

// ---------------------------------------------------------------- monthly stacked bars

function renderRevenue(d) {
  const W = 1040, H = 300, m = { t: 10, r: 10, b: 34, l: 56 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Monthly revenue split into returning and new customers" });
  const rows = d.monthly;
  const max = niceMax(Math.max(...rows.map((r) => r.revenue_new + r.revenue_returning)));
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const bw = iw / rows.length;
  const y = (v) => m.t + ih - (v / max) * ih;

  for (let i = 0; i <= 4; i++) {
    const v = (max / 4) * i;
    el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: i ? "grid" : "axis" }, svg);
    el("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = formatGBP(v, { compact: true });
  }
  rows.forEach((r, i) => {
    const x = m.l + i * bw + 2, w = bw - 4;
    const total = r.revenue_new + r.revenue_returning;
    const hRet = (r.revenue_returning / max) * ih;
    const hNew = (r.revenue_new / max) * ih;
    // Returning at the base, new stacked on top with a 2px gap.
    if (hRet > 0) el("rect", { x, y: y(r.revenue_returning), width: w, height: hRet, fill: "var(--series-1)", rx: 3 }, svg);
    if (hNew > 0) el("rect", { x, y: y(total), width: w, height: Math.max(hNew - 2, 1), fill: "var(--series-2)", rx: 3 }, svg);
    const isJan = r.month.endsWith("-01") || i === 0;
    const lbl = el("text", { x: x + w / 2, y: H - m.b + 16, "text-anchor": "middle" }, svg);
    lbl.textContent = monthLabel(r.month, false);
    if (isJan) el("text", { x: x + w / 2, y: H - m.b + 30, "text-anchor": "middle", class: "label-strong" }, svg).textContent = r.month.slice(0, 4);
    const hit = el("rect", { x: m.l + i * bw, y: m.t, width: bw, height: ih, fill: "var(--text-primary)", "fill-opacity": 0, class: "hit" }, svg);
    hit.addEventListener("mousemove", (e) => showTip(e,
      `<b>${monthLabel(r.month)}</b><br>Total ${formatGBP(total)}<br>` +
      `Returning: ${formatGBP(r.revenue_returning)} (${r.returning_customers.toLocaleString("en-GB")} customers)<br>` +
      `New: ${formatGBP(r.revenue_new)} (${r.new_customers.toLocaleString("en-GB")} customers)<br>Avg order ${formatGBP(r.aov)}`));
    hit.addEventListener("mouseleave", hideTip);
  });
  document.getElementById("chart-revenue").appendChild(svg);
}

// ---------------------------------------------------------------- cohort heatmap

function renderCohorts(d) {
  const rows = d.cohorts;
  const ages = 13;
  const cw = 58, ch = 22, lw = 150, top = 24;
  const W = lw + cw * ages + 4, H = top + ch * rows.length + 4;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Cohort retention heatmap", style: `min-width:${W * 0.8}px` });
  el("text", { x: 0, y: 14, class: "label-strong" }, svg).textContent = "First order (customers)";
  for (let a = 0; a < ages; a++) {
    el("text", { x: lw + a * cw + cw / 2, y: 14, "text-anchor": "middle" }, svg).textContent = a === 0 ? "Month 0" : `+${a}`;
  }
  const maxRet = 45;
  rows.forEach((r, i) => {
    const yy = top + i * ch;
    const greyed = i === 0;
    el("text", { x: 0, y: yy + 15, class: greyed ? "" : "label-strong" }, svg).textContent =
      `${monthLabel(r.cohort)} (${r.size.toLocaleString("en-GB")})`;
    r.retention.forEach((v, a) => {
      const x = lw + a * cw;
      const op = a === 0 ? 0.06 : Math.min(v / maxRet, 1) * 0.9 + 0.05;
      el("rect", { x: x + 1, y: yy + 1, width: cw - 2, height: ch - 2, rx: 3,
        fill: greyed || a === 0 ? "var(--axis)" : "var(--series-1)", "fill-opacity": greyed ? 0.12 : op }, svg);
      const t = el("text", { x: x + cw / 2, y: yy + 15, "text-anchor": "middle",
        style: !greyed && a > 0 && op > 0.55 ? "fill:#fff" : "" }, svg);
      t.textContent = a === 0 ? "100%" : `${v.toFixed(0)}%`;
      const hit = el("rect", { x, y: yy, width: cw, height: ch, fill: "transparent" }, svg);
      hit.addEventListener("mousemove", (e) => showTip(e,
        `<b>${monthLabel(r.cohort)} customers</b> (${r.size.toLocaleString("en-GB")})<br>` +
        (a === 0 ? "Month of first order" : `${v.toFixed(1)}% ordered ${a} month${a > 1 ? "s" : ""} later`) +
        `<br>Revenue per customer so far: ${formatGBP(r.ltv[a])}`));
      hit.addEventListener("mouseleave", hideTip);
    });
  });
  // Average row
  const yy = top + rows.length * ch;
  svg.setAttribute("viewBox", `0 0 ${W} ${H + ch + 6}`);
  el("line", { x1: 0, x2: W, y1: yy + 3, y2: yy + 3, class: "axis" }, svg);
  el("text", { x: 0, y: yy + 20, class: "label-strong", "font-weight": 650 }, svg).textContent = "Average (2010–11)";
  d.avg_retention.forEach((v, a) => {
    el("text", { x: lw + a * cw + cw / 2, y: yy + 20, "text-anchor": "middle", class: "label-strong", "font-weight": 650 }, svg)
      .textContent = `${v.toFixed(0)}%`;
  });
  document.getElementById("chart-cohorts").appendChild(svg);
}

// ---------------------------------------------------------------- LTV curve + CAC line

let ltvSvg, cacLine, cacLabel, ltvScale;

function renderLtv(d) {
  const W = 620, H = 300, m = { t: 14, r: 64, b: 36, l: 56 };
  const curve = d.avg_ltv;
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const max = niceMax(Math.max(...curve) * 1.05);
  const x = (a) => m.l + (a / (curve.length - 1)) * iw;
  const y = (v) => m.t + ih - (v / max) * ih;
  ltvScale = { x, y, m, W, max, ih };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Average cumulative revenue per customer by month" });
  for (let i = 0; i <= 4; i++) {
    const v = (max / 4) * i;
    el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: i ? "grid" : "axis" }, svg);
    el("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = formatGBP(v);
  }
  curve.forEach((_, a) => {
    if (a % 2 === 0) el("text", { x: x(a), y: H - m.b + 16, "text-anchor": "middle" }, svg).textContent = a;
  });
  el("text", { x: m.l + iw / 2, y: H - 4, "text-anchor": "middle" }, svg).textContent = "Months since first order";
  el("polyline", { points: curve.map((v, a) => `${x(a)},${y(v)}`).join(" "), fill: "none",
    stroke: "var(--series-1)", "stroke-width": 2, "stroke-linejoin": "round" }, svg);
  curve.forEach((v, a) => {
    el("circle", { cx: x(a), cy: y(v), r: 4, fill: "var(--series-1)", stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
    const hit = el("rect", { x: x(a) - iw / (curve.length - 1) / 2, y: m.t, width: iw / (curve.length - 1), height: ih, fill: "transparent" }, svg);
    hit.addEventListener("mousemove", (e) => showTip(e,
      `<b>Month ${a}</b><br>Revenue per customer so far: ${formatGBP(v)}`));
    hit.addEventListener("mouseleave", hideTip);
  });
  el("text", { x: x(curve.length - 1) + 8, y: y(curve.at(-1)) + 4, class: "label-strong" }, svg).textContent = formatGBP(curve.at(-1));
  cacLine = el("line", { x1: m.l, x2: W - m.r, stroke: "var(--series-2)", "stroke-width": 2, "stroke-dasharray": "6 4" }, svg);
  cacLabel = el("text", { x: W - m.r + 6, class: "label-strong" }, svg);
  ltvSvg = svg;
  document.getElementById("chart-ltv").appendChild(svg);
}

function updateCalc(d) {
  const f = document.getElementById("calc");
  const cac = Math.max(0, +f.cac.value || 0);
  const margin = Math.min(100, Math.max(1, +f.margin.value || 30));
  const curve = d.avg_ltv;
  const month = paybackMonth(curve, cac, margin);
  const out = document.getElementById("payback");
  if (month === null) {
    out.innerHTML = `At ${formatGBP(cac)} per customer you <b>don't break even within 12 months</b>.`;
  } else if (month === 0) {
    out.innerHTML = `The <b>first order</b> pays back ${formatGBP(cac)} on average.`;
  } else {
    out.innerHTML = `A ${formatGBP(cac)} customer pays for themselves after <b>${month} month${month > 1 ? "s" : ""}</b>.`;
  }
  // Revenue needed to break even = CAC / margin: draw it on the LTV chart.
  const needed = cac / (margin / 100);
  const { y, max, m, ih } = ltvScale;
  const yy = needed > max ? m.t : y(needed);
  cacLine.setAttribute("y1", yy); cacLine.setAttribute("y2", yy);
  cacLabel.setAttribute("y", yy + 4);
  cacLabel.textContent = needed > max ? "off chart" : "break-even";
  cacLine.style.display = needed > 0 ? "" : "none";

  document.querySelector("#maxcac tbody").innerHTML = [0, 3, 6, 12].map((mo) =>
    `<tr><td>${mo === 0 ? "First order" : `${mo} months`}</td><td>${formatGBP(maxCac(curve, margin, mo))}</td></tr>`
  ).join("");
}

// ---------------------------------------------------------------- countries

function renderCountries(d) {
  document.querySelector("#countries tbody").innerHTML = d.countries.map((c) =>
    `<tr><td>${c.country === "EIRE" ? "Ireland" : c.country}</td><td>${formatGBP(c.revenue)}</td>` +
    `<td>${c.orders.toLocaleString("en-GB")}</td><td>${c.customers.toLocaleString("en-GB")}</td>` +
    `<td>${formatGBP(c.aov)}</td><td>${c.repeat_rate.toFixed(0)}%</td></tr>`
  ).join("");
}

async function main() {
  const d = await (await fetch("data/dashboard.json")).json();
  renderKpis(d);
  renderRevenue(d);
  renderCohorts(d);
  renderLtv(d);
  renderCountries(d);
  updateCalc(d);
  document.getElementById("calc").addEventListener("input", () => updateCalc(d));
}

main();
