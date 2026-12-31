"""Decide which routes are unusually cheap today and write one alert feed per route.

A route is "cheap" when today's lowest total cost (fee plus exchange-rate margin) is at least
10% below the median of the lowest daily cost over the previous 30 days. It needs at least
7 earlier days, ignores quotes older than 36 hours, and alerts at most once a week.

feeds/XXX-YYY.xml   Atom feed per route (read it in a feed reader or a feed-to-email service)
data/alerts.json    current state per route, read by the page
"""
import csv
import json
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).parent
SITE = "https://saavun.github.io/remittance-tracker/"
WINDOW, MIN_DAYS, DROP, COOLDOWN = 30, 7, 0.10, 7


def stamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def daily_best(path, amount=None):
    """Lowest-cost current quote for each collected day."""
    best = {}
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            if amount and float(r["amount_usd"]) != amount:
                continue
            if stamp(r["collected_at"]) - stamp(r["quoted_at"]) > timedelta(hours=36):
                continue
            d = date.fromisoformat(r["date"])
            if d not in best or float(r["total_cost_usd"]) < float(best[d]["total_cost_usd"]):
                best[d] = r
    return best


def judge(best, today):
    """Return the state of a route for today."""
    prior = [float(r["total_cost_usd"]) for d, r in best.items() if today - timedelta(days=WINDOW) <= d < today]
    state = {"date": today.isoformat(), "days": len(prior), "cheap": False}
    if today not in best:
        return state
    now = best[today]
    state.update(cost=round(float(now["total_cost_usd"]), 2), provider=now["provider_name"],
                 amount=float(now["amount_usd"]))
    if len(prior) >= MIN_DAYS:
        usual = statistics.median(prior)
        state["usual"] = round(usual, 2)
        # the second term stops pennies counting as a deal when the usual cost is close to zero
        state["cheap"] = usual - state["cost"] >= max(abs(usual) * DROP, state["amount"] * 0.001)
    return state


def feed(source, target, since, entries):
    pair = f"{source}-{target}"
    link = f"{SITE}?from={source}&to={target}"
    items = entries + [{
        "date": since,
        "title": f"Watching {source} to {target}",
        "text": f"This feed posts when sending {source} to {target} gets unusually cheap. "
                f"It needs a week of saved prices before the first alert.",
    }]
    out = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom">',
           f"<title>Cheap transfer alerts: {source} to {target}</title>",
           f"<id>{SITE}feeds/{pair}.xml</id>",
           f'<link rel="self" href="{SITE}feeds/{pair}.xml"/>',
           f'<link href="{escape(link)}"/>',
           f"<updated>{items[0]['date']}T16:30:00Z</updated>",
           "<author><name>Remittance Tracker</name></author>"]
    for e in items:
        out += ["<entry>", f"<title>{escape(e['title'])}</title>",
                f"<id>{SITE}feeds/{pair}.xml#{e['date']}</id>",
                f'<link href="{escape(link)}"/>',
                f"<updated>{e['date']}T16:30:00Z</updated>",
                f"<summary>{escape(e['text'])}</summary>", "</entry>"]
    return "\n".join(out + ["</feed>", ""])


def main(today=None):
    today = today or datetime.now(timezone.utc).date()
    state_file = ROOT / "data" / "alerts.json"
    old = json.loads(state_file.read_text()) if state_file.exists() else {}
    routes = {"USD-INR": (ROOT / "data" / "quotes.csv", 500)}
    for path in sorted((ROOT / "data" / "corridors").glob("*.csv")):
        routes[path.stem] = (path, None)

    new = {}
    (ROOT / "feeds").mkdir(exist_ok=True)
    for pair, (path, amount) in routes.items():
        source, target = pair.split("-")
        best = daily_best(path, amount)
        state = judge(best, today)
        before = old.get(pair, {})
        since = before.get("since", today.isoformat())
        entries = before.get("entries", [])
        recent = entries and (today - date.fromisoformat(entries[0]["date"])).days < COOLDOWN
        if state["cheap"] and not recent:
            money = f"{state['amount']:g} {source}"
            entries = [{
                "date": today.isoformat(),
                "title": f"{source} to {target} is cheaper than usual today",
                "text": f"Sending {money} costs {state['cost']:.2f} {source} with {state['provider']}, "
                        f"against a usual {state['usual']:.2f} {source} over the past {WINDOW} days "
                        f"(fee plus exchange-rate margin). Quotes move, so check the current price before sending.",
            }] + entries[:19]
        new[pair] = {**state, "since": since, "entries": entries}
        text = feed(source, target, since, entries)
        out = ROOT / "feeds" / f"{pair}.xml"
        if not out.exists() or out.read_text() != text:
            out.write_text(text)
    state_file.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
    print(f"checked {len(new)} routes; cheap today: {[p for p, s in new.items() if s['cheap']] or 'none'}")


if __name__ == "__main__":
    main()
