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


