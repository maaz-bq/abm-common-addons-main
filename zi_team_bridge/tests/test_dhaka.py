# -*- coding: utf-8 -*-
from datetime import date, datetime, timedelta

import pytz

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_team_bridge.utils.dhaka import (
    DHAKA_TZ,
    dhaka_today,
    utc_naive_bounds_for_dhaka_date,
)


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestDhakaDayBounds(TransactionCase):

    def test_dhaka_today_is_a_date(self):
        self.assertIsInstance(dhaka_today(), date)

    def test_utc_bounds_cover_full_dhaka_day(self):
        day = date(2026, 10, 7)
        start, end = utc_naive_bounds_for_dhaka_date(day)
        self.assertEqual(start, datetime(2026, 10, 6, 18, 0, 0))
        self.assertEqual(end, datetime(2026, 10, 7, 18, 0, 0))
        local = pytz.timezone(DHAKA_TZ)
        self.assertEqual(
            pytz.utc.localize(start).astimezone(local).date(),
            day,
        )
        self.assertEqual(
            pytz.utc.localize(end - timedelta(seconds=1)).astimezone(local).date(),
            day,
        )
