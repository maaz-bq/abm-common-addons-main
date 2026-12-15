# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon

PATCH_FINALIZE = (
    'odoo.addons.custom_multi_invoice_payment.models.account_payment.'
    'AccountPayment._finalize_customer_payment'
)


@tagged('post_install', '-at_install')
class TestCustomerPaymentApprovalWorkflow(CustomerPaymentApprovalCommon):

    def test_create_stays_draft_without_journal_entry(self):
        payment = self._create_collection_payment()
        self.assertEqual(payment.state, 'draft')
        self.assertEqual(payment.approval_state, 'draft')
        self.assertTrue(payment.requires_approval)
        self.assertFalse(payment.move_line_ids)

    def test_submit_moves_to_pending_review(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        self.assertEqual(payment.state, 'draft')
        self.assertEqual(payment.approval_ids[0].action, 'submit')

    def test_manager_approve_does_not_block_finalize_writes(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        self._team_approve(payment)

        def _fake_finalize(recordset):
            for rec in recordset:
                rec.write({
                    'name': 'CPA/TEST/%s' % rec.id,
                    'state': 'posted',
                    'move_name': 'CPA/TEST/%s' % rec.id,
                })

        with patch(PATCH_FINALIZE, _fake_finalize), patch(self.PATCH_SMS):
            self._payment_as_user(self.user_manager).browse(
                payment.id
            ).action_manager_approve()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'approved')
        self.assertEqual(payment.state, 'posted')

    def test_happy_path_full_approval(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        self._team_approve(payment)
        with patch(self.PATCH_SMS), patch(PATCH_FINALIZE) as mock_finalize:
            self._payment_as_user(self.user_manager).browse(
                payment.id
            ).action_manager_approve()
        mock_finalize.assert_called_once()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'approved')
        self.assertEqual(len(payment.approval_ids), 3)

    def test_submit_sends_one_sms(self):
        payment = self._create_collection_payment()
        with patch(self.PATCH_SMS) as mock_sms:
            self._payment_as_user(self.user_so).browse(
                payment.id
            ).action_submit_for_approval()
        mock_sms.assert_called_once()

    def test_team_return_resubmit_and_approve(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        wizard = self.env['account.payment.reject.return.wizard'].with_user(
            self.user_team
        ).create({
            'payment_id': payment.id,
            'action_type': 'return_team',
            'remarks': 'Fix cheque image',
        })
        with patch(self.PATCH_SMS) as mock_sms:
            wizard.action_confirm()
        mock_sms.assert_not_called()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'returned')
        return_line = payment.approval_ids.filtered(lambda a: a.action == 'return')
        self.assertEqual(return_line.return_target, 'sales_officer')
        self._submit(payment)
        self._team_approve(payment)
        self._manager_approve(payment)
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'approved')

    def test_manager_return_to_team_goes_returned(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        self._team_approve(payment)
        wizard = self.env['account.payment.reject.return.wizard'].with_user(
            self.user_manager
        ).create({
            'payment_id': payment.id,
            'action_type': 'return_manager',
            'return_target': 'accounts_team',
            'remarks': 'Re-verify bank details',
        })
        with patch(self.PATCH_SMS) as mock_sms:
            wizard.action_confirm()
        mock_sms.assert_not_called()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'returned')
        return_line = payment.approval_ids.filtered(lambda a: a.action == 'return')
        self.assertEqual(return_line.return_target, 'accounts_team')

    def test_team_reject_sends_sms(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        wizard = self.env['account.payment.reject.return.wizard'].with_user(
            self.user_team
        ).create({
            'payment_id': payment.id,
            'action_type': 'reject',
            'remarks': 'Invalid documents',
        })
        with patch(self.PATCH_SMS) as mock_sms:
            wizard.action_confirm()
        mock_sms.assert_called_once()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'rejected')
        self.assertEqual(payment.state, 'cancelled')

    def test_cancel_from_draft(self):
        payment = self._create_collection_payment()
        self._payment_as_user(self.user_so).browse(payment.id).action_cancel_collection()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'cancelled')
        self.assertEqual(payment.state, 'cancelled')

    def test_money_receipt_context_still_auto_posts(self):
        method = self.journal.inbound_payment_method_ids[:1]
        with patch(PATCH_FINALIZE) as mock_finalize:
            self.Payment.sudo().with_context(
                from_customer_money_receipt=True,
            ).create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': self.partner.id,
                'amount': 100.0,
                'payment_date': '2026-08-23',
                'journal_id': self.journal.id,
                'payment_method_id': method.id if method else False,
                'credit_account': self.partner.customer_advance_account_id.id,
            })
        mock_finalize.assert_called()

    def test_checked_by_account_on_approved_collection(self):
        payment = self._create_collection_payment()
        payment.sudo().write({
            'approval_state': 'approved',
            'state': 'posted',
        })
        acct_mgr = self.env['res.users'].sudo().with_context(
            no_reset_password=True,
        ).create({
            'name': 'CPA Account Manager %s' % self.suffix,
            'login': 'cpa_acctmgr_%s' % self.suffix,
            'email': 'cpa_acctmgr_%s@test.invalid' % self.suffix,
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('account.group_account_manager').id,
            ])],
        })
        self._payment_as_user(acct_mgr).browse(payment.id).action_checked_account()
        payment = self._refresh(payment)
        self.assertTrue(payment.is_checked_acc)

    def test_approval_history_not_deletable(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        line = payment.approval_ids[0]
        with self.assertRaises(UserError):
            line.unlink()

    def test_manager_reject_sends_sms(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        self._team_approve(payment)
        wizard = self.env['account.payment.reject.return.wizard'].with_user(
            self.user_manager
        ).create({
            'payment_id': payment.id,
            'action_type': 'reject',
            'remarks': 'Documents not acceptable',
        })
        with patch(self.PATCH_SMS) as mock_sms:
            wizard.action_confirm()
        mock_sms.assert_called_once()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'rejected')
        self.assertEqual(payment.state, 'cancelled')

    def test_submit_skips_sms_when_no_mobile(self):
        payment = self._create_collection_payment(partner_id=self.partner_no_mobile)
        self._payment_as_user(self.user_so).browse(
            payment.id
        ).action_submit_for_approval()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'pending_review')
        bodies = ' '.join(payment.message_ids.mapped('body') or [])
        self.assertIn('no mobile', bodies.lower())

    def test_submit_skips_sms_when_opted_out(self):
        if not hasattr(self.partner, 'receive_customer_payment_sms'):
            self.skipTest('receive_customer_payment_sms not installed')
        self.partner.sudo().write({'receive_customer_payment_sms': False})
        payment = self._create_collection_payment()
        self._payment_as_user(self.user_so).browse(
            payment.id
        ).action_submit_for_approval()
        payment = self._refresh(payment)
        bodies = ' '.join(payment.message_ids.mapped('body') or [])
        self.assertIn('opted out', bodies.lower())
