# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import GmCreditApprovalCommon


@tagged('post_install', '-at_install')
class TestCreditChecks(GmCreditApprovalCommon):
    """Credit limit checks on approval and confirm paths."""

    def test_agm_approve_blocked_when_over_credit_limit(self):
        order = self._create_credit_order(state='rsm_approved')
        with self.assertRaises(ValidationError):
            self._sale_order_as_user(self.user_agm).browse(
                order.id
            ).action_agm_approve()

    def test_audit_approve_blocked_when_over_credit_limit(self):
        order = self._create_credit_order(state='agm_approved')
        with self.assertRaises(ValidationError):
            self._sale_order_as_user(self.user_audit).browse(
                order.id
            ).action_approve()

    def test_no_check_for_cash_order(self):
        order = self._create_sale_order()
        self._add_order_line(order, price_unit=500.0)
        order.sudo().write({'state': 'rsm_approved'})
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_agm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'agm_approved')

    def test_agm_approve_passes_within_credit_limit(self):
        order = self._create_credit_order(price_unit=50.0, state='rsm_approved')
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_agm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'agm_approved')

    def test_approved_state_skips_credit_check_on_confirm(self):
        order = self._create_credit_order(state='rsm_approved')
        order = self.SaleOrder.browse(order.id)
        self.assertTrue(order.credit_check_blocked)
        order.sudo().write({'credit_approval_state': 'approved'})
        order = self.SaleOrder.browse(order.id)
        self.assertFalse(order.credit_check_blocked)
        order._check_credit_sale_constraints()
