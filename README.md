# E-commerce Growth Dashboard

**Business question:** an online marketplace is growing fast. Where does the growth come from, and will it last?

**Answer in one line:** revenue was **2.4 times** higher than a year earlier, but 97% of it came from first orders, and only about **1 customer in 30** came back within a year. Growth depends on finding new customers every month.

![The dashboard](docs/overview.png)

## Key findings

| | Jan to Aug 2017 | Jan to Aug 2018 | Change |
|---|---:|---:|---:|
| Revenue (goods, without delivery) | R$3.08m | R$7.34m | +138% |
| Orders | 22,562 | 53,530 | +137% |
| New customers | 21,933 | 51,668 | +136% |
| Average order | R$137 | R$137 | +0.4% |
| Revenue from repeat orders | 2% | 3% | |

- **Good reviews don't fix it.** Of customers who gave their first order 5 stars, 3.6% came back within a year. For 1 star it was 2.9%.
- **The first order has to pay for itself.** An average new customer spends R$139 in their first month and R$144 after a year. At a 30% gross margin (an example, not Olist's figure), that leaves at most R$43 to spend on winning them.
- **Growth had already levelled off.** Orders were between 6,100 and 7,200 a month through 2018.

## How it works

`build/build_data.py` downloads the data from Kaggle, leaves out cancelled and unavailable orders, and writes `data/dashboard.json`. The page reads that file and is plain JavaScript with no libraries.

- "Came back" means ordered again on a later day within 365 days. It covers the 21,620 customers whose first order is old enough to watch for a full year.
- Customers are matched with `customer_unique_id`. The dataset's `customer_id` changes with every order, so using it would show no repeat customers at all.

```bash
pip install -r requirements.txt
python build/build_data.py      # downloads 45 MB the first time
python3 -m http.server 8000     # then open http://localhost:8000
pytest && npm test
```

## Limits

- The data only covers orders placed through Olist. Someone who came back to the same marketplace but bought from a seller outside Olist isn't counted.
- The data has no marketing costs or margins, so the calculator needs your own numbers.
- It covers 2016 to 2018 in Brazil.

## Data

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), Kaggle, CC BY-NC-SA 4.0: non-commercial use, with credit. `data/dashboard.json` holds rolled-up figures from it and is shared under the same licence.
