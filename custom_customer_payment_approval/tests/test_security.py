# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon


@tagged('post_install', '-at_install')
class TestCustomerPaymentApprovalSecurity(CustomerPaymentApprovalCommon):

    def test_sales_officer_cannot_team_approve(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_review'})
        with self.assertRaises(AccessError):
            self._payment_as_user(self.user_so).browse(payment.id).action_team_approve()

    def test_accounts_team_cannot_submit(self):
        payment = self._create_collection_payment()
        with self.assertRaises(AccessError):
            self._payment_as_user(self.user_team).browse(
                payment.id
            ).action_submit_for_approval()

    def test_manager_cannot_submit(self):
        payment = self._create_collection_payment()
        with self.assertRaises(AccessError):
            self._payment_as_user(self.user_manager).browse(
                payment.id
            ).action_submit_for_approval()

    def test_sales_officer_sees_only_own_payments(self):
        own = self._create_collection_payment(user=self.user_so)
        other = self._create_collection_payment(user=self.user_other_so)
        visible = self._payment_as_user(self.user_so).search([
            ('requires_approval', '=', True),
        ])
        self.assertIn(own.id, visible.ids)
        self.assertNotIn(other.id, visible.ids)

    def test_accounts_team_sees_all_collection_payments(self):
        own = self._create_collection_payment(user=self.user_so)
        other = self._create_collection_payment(user=self.user_other_so)
        visible = self._payment_as_user(self.user_team).search([
            ('requires_approval', '=', True),
        ])
        self.assertIn(own.id, visible.ids)
        self.assertIn(other.id, visible.ids)

    def test_cpa_groups_can_still_see_legacy_payments(self):
        # Legacy rows predate SOP: requires_approval=False (skip auto-routing).
        legacy_vals = {
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': self.partner.id,
            'amount': 100.0,
            'payment_date': '2026-01-01',
            'journal_id': self.journal.id,
            'payment_method_id': self.journal.inbound_payment_method_ids[:1].id,
            'requires_approval': False,
        }
        if getattr(self.partner, 'customer_advance_account_id', False):
            legacy_vals['credit_account'] = self.partner.customer_advance_account_id.id
        legacy = self.Payment.sudo().with_context(
            cpa_skip_approval=True,
        ).create(legacy_vals)
        self.assertFalse(legacy.requires_approval)
        for user in (self.user_so, self.user_team, self.user_manager):
            visible = self._payment_as_user(user).search([('id', '=', legacy.id)])
            self.assertTrue(
                visible,
                'User %s should see legacy payment id=%s' % (user.login, legacy.id),
            )

    def test_sales_officer_cannot_edit_pending_review(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_review'})
        with self.assertRaises(UserError):
            self._payment_as_user(self.user_so).browse(payment.id).write({
                'amount': 9999.0,
            })

    def test_accounts_team_can_edit_pending_review(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_review'})
        self._payment_as_user(self.user_team).browse(payment.id).write({
            'remarks': 'Verified documents OK',
        })
        payment = self._refresh(payment)
        self.assertEqual(payment.remarks, 'Verified documents OK')

    def test_manager_cannot_team_approve(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_review'})
        with self.assertRaises(AccessError):
            self._payment_as_user(self.user_manager).browse(
                payment.id
            ).action_team_approve()

    def test_team_cannot_manager_approve(self):
        payment = self._create_collection_payment()
        payment.sudo().write({'approval_state': 'pending_approval'})
        with self.assertRaises(AccessError):
            self._payment_as_user(self.user_team).browse(
                payment.id
            ).action_manager_approve()

    def test_so_cannot_edit_after_submit(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        with self.assertRaises(UserError):
            self._payment_as_user(self.user_so).browse(payment.id).write({
                'bank_name': 'Hacked Bank',
            })
