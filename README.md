# E-commerce Growth Dashboard

**Business question:** an online retailer's revenue looks stable year on year. Is the business healthy, where is revenue really coming from, and how much can marketing afford to spend to win a new customer?

**Answer in one line:** revenue held flat (−1.3%) only because existing customers kept buying. They brought in **91% of revenue** in the second year, up from 74%, while **new customers fell 41%** like for like. The business is living off its customer base, and a new customer is worth about £1,000 within six months, so marketing can afford to spend far more to win them.

**▶ Live dashboard: https://rishi-nair.github.io/ecommerce-growth-dashboard/**

![Dashboard overview: headline, KPI tiles and monthly revenue split into new and returning customers](docs/overview.png)

## What it shows

| Section | Question it answers |
|---|---|
| **Headline and KPI tiles** | How did the second year compare with the first? Revenue, orders, average order, new customers, share of revenue from returning customers |
| **Monthly revenue, new vs returning** | Is growth coming from new customers or the existing base? |
| **Cohort retention heatmap** | Of the customers who first ordered in a given month, what share ordered again 1, 2 ... 12 months later? |
| **Lifetime value curve** | How much revenue does an average new customer bring in over their first 12 months? |
| **CAC payback calculator** | Enter a cost to acquire a customer and a gross margin: how many months until the customer pays for themselves, and what is the most you can pay? |
| **Top countries** | Where revenue comes from, with order size and repeat rate |

Every chart has hover tooltips with the exact numbers.

## Key findings

| | Dec 2009 – Nov 2010 | Dec 2010 – Nov 2011 | Change |
|---|---:|---:|---:|
| Revenue | £8.33m | £8.22m | −1.3% |
| Orders | 18,192 | 17,626 | −3.1% |
| Average order | £458 | £467 | +1.9% |
| New customers, June–November | 1,555 | 916 | **−41%** |
| Revenue from returning customers | 74% | **91%** | |

- **Growth depends on existing customers.** New customers fell sharply while revenue held up, so the business is spending down its base. That works until enough existing customers drift away, and the cohort chart shows they do: about 1 in 5 new customers orders again in any later month.
- **A new customer is worth far more than their first order.** The average first order is £459; by month 6 a customer has spent £1,007 and by month 12 £1,571.
- **So acquisition is under-funded.** At a 30% gross margin, the business can pay up to **£302 per new customer** and still break even within six months, or £471 within a year. If acquisition currently costs less than that, it should buy more customers.
- **Christmas brings people back.** Retention jumps again 12 months after the first order (18%, up from 14%), which fits a gift wholesaler whose customers restock every autumn. September–November is the time for win-back campaigns.

![Cohort retention heatmap](docs/cohorts.png)

## How a marketing team would use it

1. **Set the acquisition budget from lifetime value, not from the first order.** The calculator turns "what is a customer worth?" into a maximum cost per customer for any payback period the finance team accepts.
2. **Track new-customer count as a headline KPI**, next to revenue. Flat revenue hid a 41% drop.
3. **Fix the second order.** Only about 1 in 5 new customers orders again in any given month over the first seven months. A welcome series and a reorder reminder at 30 and 60 days target the biggest drop in the heatmap.
4. **Time win-back campaigns for September**, ahead of the yearly restock peak.

![Lifetime value curve and CAC payback calculator](docs/ltv.png)

## How it works

1. **[`build/build_data.py`](build/build_data.py)** downloads the 1.07 million raw invoice lines, removes cancellations, returns, zero prices, postage and fee lines and orders with no customer ID, then rolls them up into one row per order.
2. Each customer's **cohort** is the month of their first order. An order is "new" if it is in the cohort month and "returning" after that.
3. For each cohort it computes the share of customers active in each later month (**retention**) and the cumulative revenue per customer (**lifetime value**). The averages are weighted by cohort size and leave out December 2009, which holds every existing customer, not just new ones.
4. Everything the page needs is written to a 10 KB file, [`data/dashboard.json`](data/dashboard.json).
5. **[`index.html`](index.html)** and **[`js/app.js`](js/app.js)** draw the dashboard in plain JavaScript and SVG with no libraries or build step, so it loads instantly on GitHub Pages. The maths for the calculator is in [`js/metrics.js`](js/metrics.js).

## Run it yourself

```bash
pip install -r requirements.txt
python build/build_data.py     # downloads the data on first run (45 MB) and rebuilds data/dashboard.json
python3 -m http.server 8000    # then open http://localhost:8000
```

## Tests

```bash
npm test     # 6 tests: payback and max-CAC maths, formatting, and consistency checks on the built data file
pytest       # 5 tests: cleaning, order and cohort roll-ups, new vs returning split, weighted averages, payback
```

The data-file checks confirm that monthly revenue adds up to the yearly totals, that lifetime value never goes down, that every cohort starts at 100% and that cohort sizes add up to the total number of customers.

## Limits

- "New" means new **to this data**. The data starts in December 2009, so some of early 2010's new customers may have bought before that. That's why the year-on-year comparison uses June to November, six months or more after the data starts.
- 84% of revenue has a customer ID. Guest orders can't be tracked across months, so they are left out of every figure.
- Later months of the lifetime value curve come from the older cohorts only, because newer customers haven't been around for 12 months yet.
- The data has no marketing spend, so the calculator takes the cost per customer as an input instead of measuring it.

## Tools

Python, pandas, plain JavaScript (ES modules), SVG, Node test runner, pytest, GitHub Pages.

## Data

Daqing Chen, *Online Retail II* dataset, UCI Machine Learning Repository (2019). https://doi.org/10.24432/C5CG6D. Licensed CC BY 4.0.
