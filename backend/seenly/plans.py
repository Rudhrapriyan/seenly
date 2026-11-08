"""Plans with their offer worked out from real data, never invented (Plans.java):
the struck-through price is the plan's regular price, seats left come from actual sign-ups,
and the countdown is the offer's real end date. An expired offer falls back to the regular price."""
from datetime import date, datetime

from . import db


def active():
    return enrich_all(db.rows("""
        SELECT p.*, (SELECT COUNT(DISTINCT s.student_id) FROM subscriptions s WHERE s.plan_id=p.id) taken
        FROM plans p WHERE p.active ORDER BY p.sort_order, p.price"""))


def for_sale():
    """What the website sells: active plans minus offers whose seats are gone (the 11th client never sees the founding batch)."""
    return [p for p in active() if not p["sold_out"]]


def enrich_all(rows):
    """Adds now_price, was_price (None when no offer), offer_live, seats_left, sold_out, days_left, save."""
    today = date.today()
    for p in rows:
        price, regular = p["price"], p.get("regular_price")
        ends = p.get("offer_ends_on")
        if isinstance(ends, datetime):
            ends = ends.date()
        elif not isinstance(ends, date):
            ends = None
        seats = p.get("seats_total")
        taken = int(p.get("taken") or 0)
        seats_left = None if seats is None else max(0, seats - taken)
        expired = ends is not None and ends < today
        live = regular is not None and regular > price and not expired
        p["now_price"] = regular if regular is not None and expired else price
        p["was_price"] = regular if live else None
        p["offer_live"] = live
        p["save"] = regular - price if live else 0
        p["seats_left"] = seats_left
        p["sold_out"] = seats_left is not None and seats_left == 0
        p["days_left"] = (ends - today).days if live and ends is not None else None
    return rows
