"""Save today's US -> India transfer quotes to data/quotes.csv.

Run once a day. Running twice on the same day replaces that day's rows.
Source: Wise's public price-comparison endpoint, which lists Wise and other providers.
"""
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

AMOUNTS = [200, 500, 1000, 2000, 5000]
URL = "https://api.wise.com/v3/comparisons/?sourceCurrency=USD&targetCurrency=INR&sendAmount={}"
DATA = Path(__file__).parent / "data" / "quotes.csv"
FIELDS = ["date", "collected_at", "amount_usd", "provider", "provider_name", "type",
          "fee_usd", "rate", "mid_rate", "received_inr", "fee_cost_usd",
          "fx_cost_usd", "total_cost_usd", "quoted_at"]


def fetch(amount, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(URL.format(amount), headers={"User-Agent": "remittance-tracker (daily research collector)"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))


def rows_for(amount, payload, now):
    for p in payload["providers"]:
        for q in p["quotes"]:
            fee, rate = float(q["fee"]), float(q["rate"])
            received = float(q["receivedAmount"])
            mid = rate / (1 - float(q["markup"]) / 100)  # real exchange rate at quote time
            if abs((amount - fee) * rate - received) > received * 0.001:
                print(f"skip {p['name']} ${amount}: numbers do not add up", file=sys.stderr)
                continue
            fx_cost = (amount - fee) * (1 - rate / mid)
            yield {
                "date": now.date().isoformat(),
                "collected_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "amount_usd": amount,
                "provider": p["alias"],
                "provider_name": p["name"],
                "type": "bank" if p["type"] == "bank" else "transfer service",
                "fee_usd": f"{fee:.2f}",
                "rate": f"{rate:.4f}",
                "mid_rate": f"{mid:.4f}",
                "received_inr": f"{received:.2f}",
                "fee_cost_usd": f"{fee:.2f}",
                "fx_cost_usd": f"{fx_cost:.2f}",
                "total_cost_usd": f"{fee + fx_cost:.2f}",
                "quoted_at": q["dateCollected"][:19] + "Z",
            }


def main():
    now = datetime.now(timezone.utc)
    new = []
    for amount in AMOUNTS:
        got = list(rows_for(amount, fetch(amount), now))
        if len(got) < 3:  # fail loudly instead of saving a thin day
            sys.exit(f"only {len(got)} quotes for ${amount}; nothing saved")
        new.extend(got)

    old = []
    if DATA.exists():
        with DATA.open(newline="") as f:
            old = [r for r in csv.DictReader(f) if r["date"] != now.date().isoformat()]

    DATA.parent.mkdir(exist_ok=True)
    with DATA.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(old + new)
    print(f"saved {len(new)} quotes for {now.date()}")


if __name__ == "__main__":
    main()
