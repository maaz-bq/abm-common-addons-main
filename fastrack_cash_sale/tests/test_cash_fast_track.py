# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import FastrackCashSaleCommon


@tagged('post_install', '-at_install', 'fastrack_cash_sale')
class TestCashFastTrack(FastrackCashSaleCommon):
    """Cash fast-track eligibility, permissions, and validate action."""

    def test_credit_partner_cash_order_is_eligible(self):
        order = self._create_cash_fast_track_order()
        self.assertTrue(order._is_cash_fast_track_eligible())

    def test_credit_payment_method_not_eligible(self):
        order = self._create_sale_order(
            partner_id=self.credit_partner.id,
            sale_payment_method='credit',
        )
        self._add_order_line(order)
        self.assertFalse(order._is_cash_fast_track_eligible())

    def test_over_credit_limit_blocks_eligibility(self):
        order = self._create_cash_fast_track_order()
        order.order_line.sudo().write({'price_unit': 150.0})
        order = self.SaleOrder.browse(order.id)
        self.assertFalse(order._is_cash_fast_track_eligible())

    def test_within_credit_limit_is_eligible(self):
        order = self._create_cash_fast_track_order()
        order.order_line.sudo().write({'price_unit': 50.0})
        order = self.SaleOrder.browse(order.id)
        self.assertTrue(order._is_cash_fast_track_eligible())

    def test_can_fast_track_only_with_group(self):
        order = self._create_cash_fast_track_order()
        order_fast = self._sale_order_as_user(self.user_fast_track).browse(order.id)
        order_officer = self._sale_order_as_user(self.user_officer).browse(order.id)
        self.assertTrue(order_fast.can_cash_fast_track_validate)
        self.assertFalse(order_officer.can_cash_fast_track_validate)

    def test_fast_track_raises_without_group(self):
        order = self._create_cash_fast_track_order()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_officer).browse(
                order.id
            ).action_cash_fast_track_validate()

    def test_fast_track_raises_when_not_eligible(self):
        order = self._create_sale_order(
            partner_id=self.credit_partner.id,
            sale_payment_method='credit',
        )
        self._add_order_line(order)
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_fast_track).browse(
                order.id
            ).action_cash_fast_track_validate()

    def test_fast_track_validate_bypasses_approval_pipeline(self):
        order = self._create_cash_fast_track_order()
        self._sale_order_as_user(self.user_fast_track).browse(
            order.id
        ).action_cash_fast_track_validate()
        order = self.SaleOrder.browse(order.id)
        self.assertTrue(order.approval_bypassed)
        self.assertEqual(order.approval_bypass_user_id, self.user_fast_track)
        self.assertTrue(order.approval_bypass_date)
        self.assertEqual(order.sale_payment_method, 'cash')
        self.assertEqual(order.state, 'done')

    def test_rsm_approve_hidden_when_fast_track_eligible(self):
        order = self._create_cash_fast_track_order()
        order_fast = self._sale_order_as_user(self.user_fast_track).browse(order.id)
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        self.assertTrue(order_fast.can_cash_fast_track_validate)
        self.assertFalse(order_fast.can_rsm_approve)
        self.assertTrue(order_rsm.can_rsm_approve)
        self.assertFalse(order_rsm.can_cash_fast_track_validate)
