# -*- coding: utf-8 -*-
"""Tests for ``sales.zone.target.line._recompute_achievement`` SQL.

Covers:
  * Sales achievement reads only posted out_invoice inside the period
    for the matching partner.sale_territory_id
  * Date filter: invoices before / after the period are excluded
  * Customers outside the targeted territory are excluded
  * Refunds (out_refund) are NOT counted (sales SQL filters type='out_invoice')
  * Draft invoices are NOT counted
  * Collection achievement reads only posted inbound customer payments
  * cron _cron_refresh_active is idempotent
  * skip-context guard short-circuits the refresh
"""
from odoo.tests.common import tagged

from .common import ZoneWiseSalesTargetCommon


@tagged("post_install", "-at_install", "zone_wise_sales_target")
class TestLineAchievement(ZoneWiseSalesTargetCommon):

    def setUp(self):
        super().setUp()
        self.target = self._make_target(target_type="sales")
        self.line_a = self._make_line(self.target, self.territory_a, amount=10000.0)
        self.line_b = self._make_line(self.target, self.territory_b, amount=5000.0)
        self.target.action_confirm()

    # ----- SALES ----------------------------------------------------------

    def test_sales_achievement_picks_in_period_invoice(self):
        self._make_invoice(self.partner_a, 1234.0, self.in_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 1234.0)

    def test_sales_achievement_ignores_before_period(self):
        self._make_invoice(self.partner_a, 999.0, self.before_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_sales_achievement_ignores_after_period(self):
        self._make_invoice(self.partner_a, 999.0, self.after_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_sales_achievement_ignores_draft_invoice(self):
        self._make_invoice(self.partner_a, 999.0, self.in_period, post=False)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_sales_achievement_ignores_out_refund(self):
        self._make_invoice(self.partner_a, 100.0, self.in_period,
                           move_type="out_refund")
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_sales_achievement_ignores_other_territory(self):
        self._make_invoice(self.partner_b, 700.0, self.in_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_sales_achievement_buckets_multi_lines(self):
        self._make_invoice(self.partner_a, 100.0, self.in_period)
        self._make_invoice(self.partner_a, 250.0, self.in_period)
        self._make_invoice(self.partner_b, 90.0, self.in_period)
        (self.line_a | self.line_b)._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 350.0)
        self.assertEqual(self.line_b.achievement_amount, 90.0)

    def test_action_refresh_button_updates_last_refresh(self):
        self._make_invoice(self.partner_a, 100.0, self.in_period)
        self.target.action_refresh_achievement()
        self.assertEqual(self.line_a.achievement_amount, 100.0)
        self.assertTrue(self.line_a.last_refresh_at)
        self.assertTrue(self.target.last_refresh_at)

    def test_skip_context_guard(self):
        self._make_invoice(self.partner_a, 100.0, self.in_period)
        self.line_a.with_context(ZWST_SKIP_REFRESH=True)._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0,
                         "Skip context must short-circuit the recompute.")
        # Without the context, the same call reflects the data:
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 100.0)

    def test_cron_idempotent(self):
        self._make_invoice(self.partner_a, 100.0, self.in_period)
        self.Line._cron_refresh_active()
        first = self.line_a.achievement_amount
        self.Line._cron_refresh_active()
        self.assertEqual(self.line_a.achievement_amount, first)

    def test_variance_compute(self):
        self._make_invoice(self.partner_a, 600.0, self.in_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.variance, 10000.0 - 600.0)


@tagged("post_install", "-at_install", "zone_wise_sales_target")
class TestCollectionAchievement(ZoneWiseSalesTargetCommon):

    def setUp(self):
        super().setUp()
        self.target = self._make_target(target_type="collection")
        self.line_a = self._make_line(self.target, self.territory_a, amount=4000.0)
        self.target.action_confirm()

    def test_collection_picks_in_period_payment(self):
        self._make_payment(self.partner_a, 500.0, self.in_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 500.0)

    def test_collection_ignores_outbound(self):
        # Outbound (vendor) payment should NOT count.
        self._make_payment(self.partner_a, 500.0, self.in_period,
                           payment_type="outbound", partner_type="supplier")
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_collection_ignores_supplier_inbound(self):
        # An inbound payment from a supplier (vendor refund) should NOT count.
        self._make_payment(self.partner_a, 500.0, self.in_period,
                           payment_type="inbound", partner_type="supplier")
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_collection_ignores_before_period(self):
        self._make_payment(self.partner_a, 500.0, self.before_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_collection_ignores_other_territory(self):
        self._make_payment(self.partner_b, 500.0, self.in_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 0.0)

    def test_collection_sums_multiple_payments(self):
        self._make_payment(self.partner_a, 100.0, self.in_period)
        self._make_payment(self.partner_a, 250.0, self.in_period)
        self.line_a._recompute_achievement()
        self.assertEqual(self.line_a.achievement_amount, 350.0)
