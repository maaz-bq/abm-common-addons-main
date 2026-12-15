# -*- coding: utf-8 -*-
"""Business calendar day for Team v4 (Asia/Dhaka).

Odoo stores Datetime as naive UTC. Date fields (visit schedule_date) are
calendar days and are compared to Asia/Dhaka's today, not the server OS tz.
"""
from datetime import datetime, time, timedelta

import pytz

from odoo import fields

DHAKA_TZ = 'Asia/Dhaka'


def dhaka_timezone():
    return pytz.timezone(DHAKA_TZ)


def dhaka_now():
    """Aware datetime in Asia/Dhaka for 'now' (from Odoo UTC now)."""
    utc_naive = fields.Datetime.from_string(fields.Datetime.now())
    return pytz.utc.localize(utc_naive, is_dst=False).astimezone(dhaka_timezone())


def dhaka_today():
    """Today's calendar date in Asia/Dhaka."""
    return dhaka_now().date()


def utc_naive_bounds_for_dhaka_date(day):
    """Inclusive start and exclusive end (UTC naive) covering a Dhaka calendar day.

    Use ``create_date >= start and create_date < end``.
    """
    local = dhaka_timezone()
    start_local = local.localize(datetime.combine(day, time.min), is_dst=False)
    end_local = local.localize(
        datetime.combine(day + timedelta(days=1), time.min), is_dst=False,
    )
    start_utc = start_local.astimezone(pytz.utc).replace(tzinfo=None)
    end_utc = end_local.astimezone(pytz.utc).replace(tzinfo=None)
    return start_utc, end_utc


def dhaka_today_utc_bounds():
    return utc_naive_bounds_for_dhaka_date(dhaka_today())
