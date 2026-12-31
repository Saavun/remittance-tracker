# US to India remittance tracker

What a family really loses on a money transfer: the fee you can see, plus the cost hidden in the exchange rate.

**Live page:** https://saavun.github.io/remittance-tracker/

![Cost of sending $500](charts/cost_today.png)

![Cost over time](charts/cost_over_time.png)

## How the cost is worked out

`total cost = fee + (amount - fee) x (1 - provider rate / mid-market rate)`

The mid-market rate is the one implied by each quote's published markup at the time it was taken.

## Data

`collect.py` saves quotes for $200, $500, $1,000, $2,000 and $5,000 once a day through GitHub Actions, into [`data/quotes.csv`](data/quotes.csv). `charts.py` redraws the charts.

Run it yourself:

```
pip install -r requirements.txt
python collect.py
python charts.py
python -m http.server
```

## Limits

- Quotes come from Wise's public comparison endpoint. Wise is also one of the providers compared. The data was not checked against every provider's own checkout.
- Wise marks this version of the endpoint as deprecated, so it may need updating.
- Payment method, delivery speed and first-transfer offers can change the price.
- Quotes more than 36 hours old at collection time are labelled and left out of the rankings and trend lines.
- A scheduled run can be late or skipped. A missing day stays missing; nothing is filled in.
