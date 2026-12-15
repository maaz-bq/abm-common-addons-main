# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon


@tagged('post_install', '-at_install')
class TestVendorPaymentApproval(CustomerPaymentApprovalCommon):

    def test_vendor_payment_full_workflow(self):
        payment = self._create_vendor_payment()
        self._submit(payment)
        self.assertEqual(self._refresh(payment).approval_state, 'pending_review')
        self._team_approve(payment)
        self.assertEqual(self._refresh(payment).approval_state, 'pending_approval')
        with patch(
            'odoo.addons.custom_customer_payment_approval.models.'
            'account_payment.AccountPaymentApproval._finalize_approved_payment'
        ) as mock_finalize:
            self._manager_approve_finalize(payment)
        mock_finalize.assert_called()
        self.assertEqual(self._refresh(payment).approval_state, 'approved')

    def test_vendor_payment_uses_vendor_advance_account(self):
        vendor = self._create_vendor()
        payment = self._create_vendor_payment(vendor=vendor, credit_account=False)
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(
            payment.credit_account, vendor.vendor_advance_account_id,
        )

    def test_vendor_payment_requires_cheque_details(self):
        payment = self._create_vendor_payment(**self._cheque_vals(complete=False))
        with self.assertRaises(UserError):
            self._payment_as_user(self.user_so).browse(
                payment.id
            ).action_submit_for_approval()

    def test_vendor_payment_accepts_complete_cheque_details(self):
        payment = self._create_vendor_payment(**self._cheque_vals())
        self._submit(payment)
        self.assertEqual(self._refresh(payment).approval_state, 'pending_review')

    def test_vendor_payment_sends_no_sms(self):
        payment = self._create_vendor_payment()
        sms_api = self.env['sms.api']
        with patch.object(
            type(sms_api), 'custom_send_ssl_sms_api',
        ) as mock_send:
            self._payment_as_user(self.user_so).browse(
                payment.id
            ).action_submit_for_approval()
        mock_send.assert_not_called()

    def test_vendor_payment_direct_post_blocked(self):
        payment = self._create_vendor_payment()
        with self.assertRaises(UserError):
            payment.post()

    def test_supplier_finalize_does_not_use_customer_logic(self):
        payment = self._create_vendor_payment()
        payment.sudo().write({'approval_state': 'approved'})
        with patch(
            'odoo.addons.custom_multi_invoice_payment.models.account_payment.'
            'AccountPayment._finalize_customer_payment'
        ) as mock_customer, patch(
            'odoo.addons.custom_multi_invoice_payment.models.account_payment.'
            'AccountPayment.post'
        ) as mock_post:
            payment.sudo()._finalize_approved_payment()
        mock_customer.assert_not_called()
        mock_post.assert_called()
