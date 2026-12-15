# -*- coding: utf-8 -*-
"""Dashboard-wizard tests.

Covers:
  * onchange of target_id fills date / type
  * onchange of employee_id restricts territories
  * action_compute returns sales achievement bucketed by month (single row)
  * action_compute respects zone_level (territory vs area)
  * action_compute filters by territory_ids when set
  * date constraint on the wizard rejects bad ranges
"""
from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests.common import tagged

from .common import ZoneWiseSalesTargetCommon


@tagged("post_install", "-at_install", "zone_wise_sales_target")
class TestAchievementDashboardWizard(ZoneWiseSalesTargetCommon):

    def setUp(self):
        super().setUp()
        self.target = self._make_target(target_type="sales")
        self.line_a = self._make_line(self.target, self.territory_a, amount=10000.0)
        self.line_b = self._make_line(self.target, self.territory_b, amount=5000.0)
        self.target.action_confirm()

    def _new_wizard(self, **kwargs):
        defaults = {
            "target_type": "sales",
            "date_from":   self.date_start,
            "date_to":     self.date_end,
            "granularity": "month",
            "zone_level":  "territory",
        }
        defaults.update(kwargs)
        return self.Wizard.create(defaults)

    def test_date_constraint(self):
        with self.assertRaises(ValidationError):
            self._new_wizard(
                date_from=date(2026, 5, 31),
                date_to=date(2026, 5, 1),
            )

    def test_onchange_target_fills_dates(self):
        wiz = self.Wizard.new({"target_id": self.target.id})
        wiz._onchange_target_id()
        self.assertEqual(wiz.target_type, "sales")
        self.assertEqual(wiz.date_from, self.target.date_start)
        self.assertEqual(wiz.date_to, self.target.date_end)

    def test_onchange_employee_restricts_territories(self):
        wiz = self.Wizard.new({"employee_id": self.emp_so.id})
        wiz._onchange_employee_id()
        # ``Wizard.new`` wraps reachable records in a NewId namespace, so
        # compare by ``.ids`` (origin) rather than record identity.
        territory_ids = wiz.territory_ids.ids
        self.assertIn(self.territory_a.id, territory_ids)
        self.assertNotIn(self.territory_b.id, territory_ids)

    def test_compute_returns_bucket_per_zone(self):
        self._make_invoice(self.partner_a, 200.0, self.in_period)
        self._make_invoice(self.partner_b, 50.0, self.in_period)
        wiz = self._new_wizard()
        wiz.action_compute()
        # One bucket (May 2026) per zone -> two rows
        zones = {r.zone_id: r.achievement_amount for r in wiz.result_line_ids}
        self.assertEqual(zones.get(self.territory_a.id), 200.0)
        self.assertEqual(zones.get(self.territory_b.id), 50.0)

    def test_compute_zone_level_area(self):
        self._make_invoice(self.partner_a, 200.0, self.in_period)
        self._make_invoice(self.partner_b, 50.0, self.in_period)
        wiz = self._new_wizard(
            zone_level="area",
            territory_ids=[(6, 0, [self.territory_a.id, self.territory_b.id])],
        )
        wiz.action_compute()
        # Both customers roll into the same area -> a single row of 250.
        rows = wiz.result_line_ids.filtered(
            lambda r: r.zone_id == self.area.id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.achievement_amount, 250.0)

    def test_compute_filtered_by_territory_ids(self):
        self._make_invoice(self.partner_a, 200.0, self.in_period)
        self._make_invoice(self.partner_b, 50.0, self.in_period)
        wiz = self._new_wizard(territory_ids=[(6, 0, [self.territory_a.id])])
        wiz.action_compute()
        self.assertEqual(len(wiz.result_line_ids), 1)
        self.assertEqual(wiz.result_line_ids.zone_id, self.territory_a.id)
        self.assertEqual(wiz.result_line_ids.achievement_amount, 200.0)

    def test_compute_target_amount_for_zone(self):
        self._make_invoice(self.partner_a, 200.0, self.in_period)
        wiz = self._new_wizard(
            target_id=self.target.id,
            zone_level="area",
            territory_ids=[(6, 0, [self.territory_a.id, self.territory_b.id])],
        )
        wiz.action_compute()
        # The area's target_amount is the sum of both line_a (10000) + line_b (5000).
        row = wiz.result_line_ids.filtered(
            lambda r: r.zone_id == self.area.id)
        self.assertEqual(len(row), 1)
        self.assertEqual(row.target_amount, 15000.0)
        self.assertEqual(row.achievement_amount, 200.0)
        self.assertEqual(row.variance, 15000.0 - 200.0)

    def test_compute_collection_uses_payments(self):
        coll_target = self._make_target(target_type="collection")
        self._make_line(coll_target, self.territory_a, amount=4000.0)
        coll_target.action_confirm()
        self._make_payment(self.partner_a, 100.0, self.in_period)
        wiz = self._new_wizard(target_type="collection")
        wiz.action_compute()
        zones = {r.zone_id: r.achievement_amount for r in wiz.result_line_ids}
        self.assertEqual(zones.get(self.territory_a.id), 100.0)

    def test_action_view_graph_returns_action(self):
        wiz = self._new_wizard()
        wiz.action_compute()
        action = wiz.action_view_graph()
        self.assertEqual(action["res_model"],
                         "sales.zone.achievement.dashboard.line")
        self.assertEqual(action["view_mode"], "graph,pivot,tree")
