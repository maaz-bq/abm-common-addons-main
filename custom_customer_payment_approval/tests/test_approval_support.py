# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon


@tagged('post_install', '-at_install')
class TestApprovalSupport(CustomerPaymentApprovalCommon):
    """Approval Support group: full workflow without Sales Officer role."""

    def test_support_can_submit_team_and_final_approve(self):
        payment = self._create_collection_payment(user=self.user_support)
        self._submit(payment, user=self.user_support)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')

        self._team_approve(payment, user=self.user_support)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_approval')

        self._manager_approve(payment, user=self.user_support)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'approved')

    def test_support_sees_other_sales_officer_payments(self):
        other_payment = self._create_collection_payment(user=self.user_other_so)
        visible = self._payment_as_user(self.user_support).search([
            ('id', '=', other_payment.id),
        ])
        self.assertTrue(visible)

    def test_support_permission_flags(self):
        payment = self._create_collection_payment(user=self.user_other_so)
        view = self._payment_as_user(self.user_support).browse(payment.id)
        self.assertTrue(view.can_submit)
        payment.sudo().write({'approval_state': 'pending_review'})
        view = self._payment_as_user(self.user_support).browse(payment.id)
        self.assertTrue(view.can_team_approve)
        payment.sudo().write({'approval_state': 'pending_approval'})
        view = self._payment_as_user(self.user_support).browse(payment.id)
        self.assertTrue(view.can_manager_approve)
