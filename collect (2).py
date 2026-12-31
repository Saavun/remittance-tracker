"""Save today's transfer quotes.

data/quotes.csv                US -> India at five amounts
data/corridors/XXX-YYY.csv     every other currency pair, at one amount (about US$500)

Run once a day. Running twice on the same day replaces that day's rows.
Source: Wise's public price-comparison endpoint, which lists Wise and other providers.
It limits how fast you can ask, so this goes slowly and waits when told to.
"""
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

AMOUNTS = [200, 500, 1000, 2000, 5000]
# about US$500 in each currency
STANDARD = {"USD": 500, "EUR": 500, "GBP": 400, "JPY": 75000, "CNY": 3500, "AUD": 700, "CAD": 700,
            "CHF": 400, "HKD": 4000, "SGD": 700, "SEK": 5000, "NZD": 800, "INR": 45000, "MXN": 9000, "PHP": 30000}
# currencies with more than one company quoting money sent from them
SENDERS = ["USD", "EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "HKD", "SGD", "SEK", "NZD"]
URL = "https://api.wise.com/v3/comparisons/?sourceCurrency={}&targetCurrency={}&sendAmount={}"
ROOT = Path(__file__).parent / "data"
DATA = ROOT / "quotes.csv"
PAUSE = 3  # seconds between requests
FIELDS = ["date", "collected_at", "amount_usd", "provider", "provider_name", "type",
          "fee_usd", "rate", "mid_rate", "received_inr", "fee_cost_usd",
          "fx_cost_usd", "total_cost_usd", "quoted_at"]
# In corridor files the _usd columns are in the sending currency and received_inr in the receiving one.


def fetch(source, target, amount, tries=4):
    for attempt in range(tries):
        time.sleep(PAUSE)
        try:
            req = urllib.request.Request(URL.format(source, target, amount),
                                         headers={"User-Agent": "remittance-tracker (daily research collector)"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if attempt == tries - 1:
                raise
            wait = int(err.headers.get("Retry-After") or 30) if err.code == 429 else 15
            time.sleep(min(wait, 600) + 2)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(15)


def best_option(quotes):
    """A company can list several payment options: keep its best current one."""
    def score(q):
        quoted = str(q.get("dateCollected") or "")[:10]
        return (quoted, float(q.get("receivedAmount") or 0))
    return [max(quotes, key=score)] if quotes else []


def rows_for(amount, payload, now):
    for p in payload["providers"]:
        for q in best_option(p["quotes"]):
            if None in (q.get("fee"), q.get("rate"), q.get("markup"), q.get("receivedAmount")):
                continue
            fee, rate = float(q["fee"]), float(q["rate"])
            received = float(q["receivedAmount"])
            mid = rate / (1 - float(q["markup"]) / 100)  # real exchange rate at quote time
            if received <= 0 or abs((amount - fee) * rate - received) > max(received * 0.001, 1):
                print(f"skip {p['name']} {amount}: numbers do not add up", file=sys.stderr)
                continue
            fx_cost = (amount - fee) * (1 - rate / mid)
            yield {
                "date": now.date().isoformat(),
                "collected_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "amount_usd": amount,
                "provider": p["alias"],
                "provider_name": p["name"].replace(",", ""),
                "type": "bank" if p["type"] == "bank" else "transfer service",
                "fee_usd": f"{fee:.2f}",
                "rate": f"{rate:.8g}",
                "mid_rate": f"{mid:.8g}",
                "received_inr": f"{received:.2f}",
                "fee_cost_usd": f"{fee:.2f}",
                "fx_cost_usd": f"{fx_cost:.2f}",
                "total_cost_usd": f"{fee + fx_cost:.2f}",
                "quoted_at": q["dateCollected"][:19] + "Z",
            }


def save(path, new, today):
    old = []
    if path.exists():
        with path.open(newline="") as f:
            old = [r for r in csv.DictReader(f) if r["date"] != today]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(old + new)


def main():
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()

    new = []
    for amount in AMOUNTS:
        got = list(rows_for(amount, fetch("USD", "INR", amount), now))
        if len(got) < 3:  # fail loudly instead of saving a thin day
            sys.exit(f"only {len(got)} quotes for ${amount}; nothing saved")
        new.extend(got)
    save(DATA, new, today)
    print(f"saved {len(new)} US to India quotes for {today}")

    pairs = [(a, b) for a in SENDERS for b in STANDARD if a != b and (a, b) != ("USD", "INR")]
    failed, saved, started = [], 0, time.time()
    for source, target in pairs:
        if time.time() - started > 45 * 60:
            failed.append(f"{source}-{target}")
            continue
        try:
            got = list(rows_for(STANDARD[source], fetch(source, target, STANDARD[source]), datetime.now(timezone.utc)))
        except Exception as err:
            print(f"{source}-{target} failed: {err}", file=sys.stderr)
            failed.append(f"{source}-{target}")
            continue
        if got:
            for row in got:
                row["date"] = today
            save(ROOT / "corridors" / f"{source}-{target}.csv", got, today)
            saved += 1
    print(f"saved {saved} other currency pairs; {len(failed)} failed: {' '.join(failed)}")
    if len(failed) > len(pairs) / 2:
        print("::warning::more than half of the currency pairs failed today")


if __name__ == "__main__":
    main()
