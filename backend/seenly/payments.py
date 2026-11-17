"""In-person payments, the subscriptions they start or extend, and the referral rules that hang off them (Payments.java)."""
import calendar
import math
import re
from datetime import date

from . import db, mailer
from .web import Problem

REFERRAL_DISCOUNT = 50
MAX_REWARDS_PER_MONTH = 5


def plus_months(d, n):
    """Java LocalDate.plusMonths: same day, clamped to the month's last day."""
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


