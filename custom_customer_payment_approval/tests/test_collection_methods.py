# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon


@tagged('post_install', '-at_install')
class TestCustomerPaymentCollectionMethods(CustomerPaymentApprovalCommon):

    def test_submit_cheque_complete(self):
        payment = self._create_collection_payment(**self._cheque_vals())
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        self.assertEqual(payment.collection_payment_method, 'cheque')

    def test_submit_bank_transfer_complete(self):
        payment = self._create_collection_payment(**self._bank_transfer_vals())
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        self.assertEqual(payment.collection_payment_method, 'bank_transfer')

    def test_submit_cash_to_company(self):
        payment = self._create_collection_payment(
            collection_payment_method='cash',
            cash_submission_type='cash_to_company',
        )
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        self.assertEqual(payment.cash_submission_type, 'cash_to_company')

    def test_submit_cash_bank_deposit_complete(self):
        payment = self._create_collection_payment(**self._cash_bank_deposit_vals())
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        self.assertEqual(payment.cash_submission_type, 'bank_deposit')

    def test_submit_cash_mobile_bkash_complete(self):
        payment = self._create_collection_payment(
            **self._cash_mobile_vals(provider='bkash')
        )
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        self.assertEqual(payment.mobile_provider, 'bkash')

    def test_submit_cash_mobile_nagad_complete(self):
        payment = self._create_collection_payment(
            **self._cash_mobile_vals(provider='nagad')
        )
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.mobile_provider, 'nagad')

    def test_submit_cash_mobile_other_complete(self):
        payment = self._create_collection_payment(
            **self._cash_mobile_vals(provider='other')
        )
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.mobile_provider, 'other')
