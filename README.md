# Remittance tracker

What a family really loses on a money transfer: the fee you can see, plus the cost hidden in the exchange rate. Started with US to India, now 15 currencies.

## Coverage

USD, EUR, GBP, JPY, CNY, AUD, CAD, CHF, HKD, SGD, SEK, NZD, INR, MXN, PHP. The data source has no quotes for money sent from INR, and only Wise for money sent from CNY, MXN or PHP. `?from=GBP&to=INR` opens a direction.

The charts below are US to India.

**Live page:** https://saavun.github.io/remittance-tracker/

![Cost of sending $500](charts/cost_today.png)

![Cost over time](charts/cost_over_time.png)

![Fee and margin over time](charts/fee_and_margin.png)

The page takes any amount and asks for live quotes. If that fails it shows an estimate from the last saved day. `?amount=250` in the address opens with that amount, and `?need=50000` opens the reverse view: what each company charges to deliver that many rupees. A table also shows what a monthly transfer costs over a year at today's prices.

## Alerts

After each daily collection, `alerts.py` checks every saved route. A route is cheap when its lowest total cost is at least 10% under the median of the past 30 days. It needs 7 earlier days of prices and posts at most once a week. Each route has an Atom feed in `feeds/`, for example [`feeds/USD-INR.xml`](https://saavun.github.io/remittance-tracker/feeds/USD-INR.xml). The page links it to [Blogtrottr](https://blogtrottr.com/), a free third-party feed-to-email service (ad supported), so this project stores no email addresses. There are no WhatsApp alerts.

## How the cost is worked out

`total cost = fee + (amount - fee) x (1 - provider rate / mid-market rate)`

The mid-market rate is the one implied by each quote's published markup at the time it was taken.

## Data

`collect.py` runs once a day through GitHub Actions. US to India is saved at $200, $500, $1,000, $2,000 and $5,000 into [`data/quotes.csv`](data/quotes.csv). Other directions are saved at about US$500 into `data/corridors/`. `charts.py` redraws the charts and `alerts.py` updates the alert feeds.

Run it yourself:

```
pip install -r requirements.txt
python collect.py
python charts.py
python alerts.py
python -m http.server
```

## Limits

- Quotes come from Wise's public comparison endpoint. Wise is also one of the providers compared. A one-time spot check against some providers' public pages is on the live page; nothing was checked at checkout.
- Wise marks this version of the endpoint as deprecated, so it may need updating.
- Payment method, delivery speed and first-transfer offers can change the price.
- Quotes more than 36 hours old at collection time are labelled and left out of the rankings and trend lines.
- A scheduled run can be late or skipped. A missing day stays missing; nothing is filled in.
