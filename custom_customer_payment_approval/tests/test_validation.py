# -*- coding: utf-8 -*-
from unittest.mock import PropertyMock, patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon


@tagged('post_install', '-at_install')
class TestCustomerPaymentApprovalValidation(CustomerPaymentApprovalCommon):

    def test_submit_requires_journal(self):
        payment = self._create_collection_payment()
        with patch.object(
            type(payment),
            'journal_id',
            new_callable=PropertyMock,
            return_value=self.env['account.journal'],
        ):
            with self.assertRaises(UserError):
                payment._validate_before_submit()

    def test_submit_requires_credit_account(self):
        payment = self._create_collection_payment()
        empty_account = self.env['account.account']
        with patch.object(
            type(payment),
            'credit_account',
            new_callable=PropertyMock,
            return_value=empty_account,
        ), patch.object(
            type(payment.partner_id),
            'customer_advance_account_id',
            new_callable=PropertyMock,
            return_value=empty_account,
        ):
            with self.assertRaises(UserError):
                payment._validate_before_submit()

    def test_submit_cheque_missing_fields(self):
        payment = self._create_collection_payment(
            collection_payment_method='cheque',
            cash_submission_type=False,
            cheque_number=False,
            cheque_image_ids=[(5, 0, 0)],
        )
        with self.assertRaises(UserError):
            self._submit(payment)

    def test_submit_bank_transfer_missing_attachment(self):
        payment = self._create_collection_payment(
            collection_payment_method='bank_transfer',
            cash_submission_type=False,
            bank_name='City Bank',
            collection_transaction_id='TXN-1',
            transfer_receipt_ids=[(5, 0, 0)],
        )
        with self.assertRaises(UserError):
            self._submit(payment)

    def test_cannot_delete_non_draft_collection_payment(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_review'})
        with self.assertRaises(UserError):
            self._payment_as_user(self.user_so).browse(payment.id).unlink()

    def test_cash_requires_submission_type(self):
        with self.assertRaises(Exception):
            self._create_collection_payment(
                collection_payment_method='cash',
                cash_submission_type=False,
            )

    def test_submit_amount_must_be_positive(self):
        payment = self._create_collection_payment(amount=0.0)
        with self.assertRaises(UserError):
            self._submit(payment)

    def test_submit_cash_bank_deposit_missing_fields(self):
        payment = self._create_collection_payment(
            **self._cash_bank_deposit_vals(complete=False)
        )
        with self.assertRaises(UserError):
            self._submit(payment)

    def test_submit_cash_mobile_missing_fields(self):
        payment = self._create_collection_payment(
            **self._cash_mobile_vals(complete=False)
        )
        with self.assertRaises(UserError):
            self._submit(payment)

    def test_submit_bank_transfer_missing_bank_name(self):
        vals = self._bank_transfer_vals()
        vals['bank_name'] = False
        payment = self._create_collection_payment(**vals)
        with self.assertRaises(UserError):
            self._submit(payment)

    def test_cannot_submit_from_pending_review(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_review'})
        with self.assertRaises(Exception):
            self._submit(payment)

    def test_cannot_cancel_after_submit(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        with self.assertRaises(Exception):
            self._payment_as_user(self.user_so).browse(
                payment.id
            ).action_cancel_collection()
