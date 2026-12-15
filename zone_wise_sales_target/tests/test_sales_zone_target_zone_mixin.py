# -*- coding: utf-8 -*-
"""Mixin tests: parent-zone forms (Area / Region / Division / Cluster)
must expose the rolled-up Sales / Collection target & achievement read
from the underlying ``sales.zone.target.line`` rows.
"""
import calendar
from datetime import date

from odoo.tests.common import tagged

from .common import ZoneWiseSalesTargetCommon


@tagged("post_install", "-at_install", "zone_wise_sales_target")
class TestZoneMixin(ZoneWiseSalesTargetCommon):

    def setUp(self):
        super().setUp()
        # Make today fall inside the period for active-target lookup.
        # Cannot freeze "today" in Odoo easily; instead use a period that
        # contains today.
        today = date.today()
        self.target_start = today.replace(day=1)
        last_day = calendar.monthrange(today.year, today.month)[1]
        # Use last day of month (not 1st of next month) to avoid overlapping
        # an existing active target that starts on the 1st of next month.
        self.target_end = today.replace(day=last_day)

        self.target = self._make_target(
            target_type="sales",
            date_start=self.target_start,
            date_end=self.target_end,
        )
        self.line_a = self._make_line(self.target, self.territory_a, amount=1000.0)
        self.line_b = self._make_line(self.target, self.territory_b, amount=2000.0)
        # Inject a deterministic achievement so we don't rely on SQL date
        # alignment in this test.
        self.line_a.with_context(ZWST_SKIP_REFRESH=True).write({
            "achievement_amount": 400.0,
        })
        self.line_b.with_context(ZWST_SKIP_REFRESH=True).write({
            "achievement_amount": 600.0,
        })
        # Confirm the header (skip the SQL refresh that would zero things out)
        self.target.with_context(ZWST_SKIP_REFRESH=True).action_confirm()
        # And restore the achievement amounts (action_confirm calls refresh).
        self.line_a.with_context(ZWST_SKIP_REFRESH=True).write({
            "achievement_amount": 400.0,
        })
        self.line_b.with_context(ZWST_SKIP_REFRESH=True).write({
            "achievement_amount": 600.0,
        })

    def test_area_sums_underlying_territory_lines(self):
        area = self.area.with_context()  # fresh recordset
        # Invalidate cache to recompute
        area.invalidate_cache()
        self.assertEqual(area.sales_target_amount, 3000.0)
        self.assertEqual(area.sales_achievement_amount, 1000.0)
        self.assertEqual(area.sales_variance, 2000.0)

    def test_region_sums_underlying_territory_lines(self):
        region = self.region
        region.invalidate_cache()
        self.assertEqual(region.sales_target_amount, 3000.0)
        self.assertEqual(region.sales_achievement_amount, 1000.0)

    def test_division_sums(self):
        self.division.invalidate_cache()
        self.assertEqual(self.division.sales_target_amount, 3000.0)
        self.assertEqual(self.division.sales_achievement_amount, 1000.0)

    def test_cluster_sums(self):
        self.cluster.invalidate_cache()
        self.assertEqual(self.cluster.sales_target_amount, 3000.0)
        self.assertEqual(self.cluster.sales_achievement_amount, 1000.0)

    def test_territory_sees_its_single_line(self):
        self.territory_a.invalidate_cache()
        self.assertEqual(self.territory_a.sales_target_amount, 1000.0)
        self.assertEqual(self.territory_a.sales_achievement_amount, 400.0)
        self.assertEqual(self.territory_a.sales_variance, 600.0)

    def test_action_open_target_lines_returns_action(self):
        action = self.area.action_open_target_lines()
        self.assertEqual(action["res_model"], "sales.zone.target.line")
        # The action's domain is a list of 3-tuple leaves
        # (field, operator, value); just check that the expected ancestor
        # field appears among them.
        flat = [d[0] for d in action.get("domain", [])]
        self.assertIn("sale_area_id", flat)

    def test_zone_target_line_count_reflects_lines(self):
        self.area.invalidate_cache()
        self.assertEqual(self.area.zone_target_line_count, 2)
