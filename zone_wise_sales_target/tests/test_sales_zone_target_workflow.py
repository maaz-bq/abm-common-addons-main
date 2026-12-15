# -*- coding: utf-8 -*-
"""Workflow & validation tests for ``sales.zone.target`` and its lines.

Covers:
  * sequence-on-create
  * date constraint
  * line target_amount sign check
  * unique(target_id, leaf_zone_id) constraint
  * state transitions (draft -> active -> closed, cancel paths)
  * non-overlap rule (active only)
  * total roll-up onto header
  * unlink guard
"""
from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import tagged

from .common import ZoneWiseSalesTargetCommon


@tagged("post_install", "-at_install", "zone_wise_sales_target")
class TestSalesZoneTargetWorkflow(ZoneWiseSalesTargetCommon):

    def test_create_assigns_sequence(self):
        target = self._make_target()
        self.assertTrue(target.name)
        self.assertNotEqual(target.name, "New")
        self.assertTrue(target.name.startswith("ZST/"),
                        "Sequence must start with 'ZST/', got %s" % target.name)

    def test_date_constraint_rejects_end_before_start(self):
        with self.assertRaises(ValidationError):
            self._make_target(
                date_start=date(2026, 5, 31),
                date_end=date(2026, 5, 1),
            )

    def test_line_negative_target_raises(self):
        target = self._make_target()
        with self.assertRaises(ValidationError):
            self._make_line(target, self.territory_a, amount=-100.0)

    def test_unique_target_leaf(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=100.0)
        with self.assertRaises(Exception):
            self._make_line(target, self.territory_a, amount=200.0)

    def test_action_confirm_requires_lines(self):
        target = self._make_target()
        with self.assertRaises(UserError):
            target.action_confirm()

    def test_action_confirm_requires_positive_amounts(self):
        target = self._make_target()
        line = self._make_line(target, self.territory_a, amount=100.0)
        # bypass _check_target_amount by zeroing through SQL-friendly write
        line.target_amount = 0.0
        with self.assertRaises(UserError):
            target.action_confirm()

    def test_state_transitions_happy_path(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        self.assertEqual(target.state, "draft")
        target.action_confirm()
        self.assertEqual(target.state, "active")
        target.action_close()
        self.assertEqual(target.state, "closed")

    def test_cannot_cancel_closed(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        target.action_confirm()
        target.action_close()
        with self.assertRaises(UserError):
            target.action_cancel()

    def test_cannot_reset_closed(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        target.action_confirm()
        target.action_close()
        with self.assertRaises(UserError):
            target.action_reset_to_draft()

    def test_cannot_reset_active(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        target.action_confirm()
        with self.assertRaises(UserError):
            target.action_reset_to_draft()

    def test_reopen_closed_posts_chatter_and_sets_draft(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        self._make_line(target, self.territory_b, amount=500.0)
        target.action_confirm()
        target.action_close()
        reason = "Closed by mistake during review"
        wiz = self.env["sales.zone.target.reopen.wizard"].create({
            "target_id": target.id,
            "reason": reason,
        })
        wiz.action_reopen()
        self.assertEqual(target.state, "draft")
        # State tracking also posts a message when state -> draft; find our note.
        msg = self.env["mail.message"].search([
            ("model", "=", "sales.zone.target"),
            ("res_id", "=", target.id),
            ("body", "ilike", reason),
        ], limit=1)
        self.assertTrue(msg, "Reopen should post a chatter note with the reason.")
        self.assertIn(reason, msg.body)
        self.assertIn(self.territory_a.display_name, msg.body)
        self.assertIn(self.territory_b.display_name, msg.body)

    def test_reopen_wizard_requires_reason(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        target.action_confirm()
        target.action_close()
        with self.assertRaises(ValidationError):
            self.env["sales.zone.target.reopen.wizard"].create({
                "target_id": target.id,
                "reason": "   ",
            })

    def test_reopen_only_from_closed(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        with self.assertRaises(UserError):
            target.action_reopen()

    def test_reopen_then_confirm_checks_overlap(self):
        """After reopen, confirming again must respect active overlap."""
        t1 = self._make_target()
        self._make_line(t1, self.territory_a, amount=1000.0)
        t1.action_confirm()
        t1.action_close()

        t2 = self._make_target()
        self._make_line(t2, self.territory_b, amount=2000.0)
        t2.action_confirm()

        wiz = self.env["sales.zone.target.reopen.wizard"].create({
            "target_id": t1.id,
            "reason": "Need to adjust targets",
        })
        wiz.action_reopen()
        self.assertEqual(t1.state, "draft")
        with self.assertRaises(ValidationError):
            t1.action_confirm()

    def test_cancel_then_reset(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        target.action_cancel()
        self.assertEqual(target.state, "cancelled")
        target.action_reset_to_draft()
        self.assertEqual(target.state, "draft")

    def test_unlink_protected_unless_draft_or_cancelled(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=1000.0)
        target.action_confirm()
        with self.assertRaises(UserError):
            target.unlink()
        target.action_close()
        with self.assertRaises(UserError):
            target.unlink()

    def test_no_overlap_active(self):
        """Two ACTIVE sales targets cannot share dates; draft is exempt."""
        t1 = self._make_target()
        self._make_line(t1, self.territory_a, amount=1000.0)
        t1.action_confirm()  # now active

        t2 = self._make_target(
            date_start=self.date_start, date_end=self.date_end,
        )
        self._make_line(t2, self.territory_b, amount=2000.0)
        with self.assertRaises(ValidationError):
            t2.action_confirm()

        # ``action_confirm`` pre-validates the overlap so no state UPDATE
        # is issued when it fails: t2 stays in draft.
        self.assertEqual(t2.state, "draft")

    def test_no_overlap_different_kind_is_allowed(self):
        sales = self._make_target(target_type="sales")
        self._make_line(sales, self.territory_a, amount=1000.0)
        sales.action_confirm()

        coll = self._make_target(target_type="collection")
        self._make_line(coll, self.territory_a, amount=500.0)
        coll.action_confirm()
        self.assertEqual(coll.state, "active")

    def test_header_totals_aggregate(self):
        target = self._make_target()
        self._make_line(target, self.territory_a, amount=100.0)
        self._make_line(target, self.territory_b, amount=250.0)
        self.assertEqual(target.total_target_amount, 350.0)
        self.assertEqual(target.line_count, 2)
        self.assertEqual(target.total_variance, 350.0)
