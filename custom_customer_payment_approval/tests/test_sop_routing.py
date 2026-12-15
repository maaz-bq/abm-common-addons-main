# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import CustomerPaymentApprovalCommon

PATCH_FINALIZE = (
    'odoo.addons.custom_multi_invoice_payment.models.account_payment.'
    'AccountPayment._finalize_customer_payment'
)


@tagged('post_install', '-at_install')
class TestCustomerPaymentSopRouting(CustomerPaymentApprovalCommon):

    def test_inbound_customer_create_requires_approval(self):
        method = self._payment_method('inbound')
        with patch(PATCH_FINALIZE) as mock_finalize:
            payment = self.Payment.sudo().create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': self.partner.id,
                'amount': 100.0,
                'payment_date': '2026-08-23',
                'journal_id': self.journal.id,
                'payment_method_id': method.id if method else False,
                'credit_account': self.partner.customer_advance_account_id.id,
            })
        self.assertTrue(payment.requires_approval)
        self.assertEqual(payment.approval_state, 'draft')
        self.assertEqual(payment.state, 'draft')
        mock_finalize.assert_not_called()

    def test_outbound_supplier_create_requires_approval(self):
        method = self._payment_method('outbound')
        vendor = self._create_vendor()
        with patch(PATCH_FINALIZE) as mock_finalize:
            payment = self.Payment.sudo().create({
                'payment_type': 'outbound',
                'partner_type': 'supplier',
                'partner_id': vendor.id,
                'amount': 100.0,
                'payment_date': '2026-08-23',
                'journal_id': self.journal.id,
                'payment_method_id': method.id if method else False,
            })
        self.assertTrue(payment.requires_approval)
        self.assertEqual(payment.approval_state, 'draft')
        self.assertEqual(payment.state, 'draft')
        mock_finalize.assert_not_called()

    def test_money_receipt_context_skips_approval(self):
        method = self._payment_method('inbound')
        with patch(PATCH_FINALIZE) as mock_finalize:
            payment = self.Payment.sudo().with_context(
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
        self.assertFalse(payment.requires_approval)
        mock_finalize.assert_called()

    def test_name_assigned_on_create(self):
        payment = self._create_collection_payment()
        self.assertTrue(
            payment.name,
            'Draft collection payments must get their number on create.',
        )

    def test_vendor_name_assigned_on_create(self):
        payment = self._create_vendor_payment()
        self.assertTrue(payment.name)

    def test_name_unchanged_through_approval(self):
        payment = self._create_collection_payment()
        name = payment.name
        self._submit(payment)
        self._team_approve(payment)
        self._manager_approve(payment)
        self.assertEqual(self._refresh(payment).name, name)

    def test_names_are_distinct_per_payment(self):
        first = self._create_collection_payment()
        second = self._create_collection_payment()
        self.assertNotEqual(first.name, second.name)

    def test_reject_and_cancel_sync_accounting_state(self):
        payment = self._create_collection_payment()
        self._submit(payment)
        wizard = self.env['account.payment.reject.return.wizard'].with_user(
            self.user_team
        ).create({
            'payment_id': payment.id,
            'action_type': 'reject',
            'remarks': 'Test reject sync',
        })
        with patch(self.PATCH_SMS):
            wizard.action_confirm()
        payment = self._refresh(payment)
        self.assertEqual(payment.approval_state, 'rejected')
        self.assertEqual(payment.state, 'cancelled')

        payment2 = self._create_collection_payment()
        self._payment_as_user(self.user_so).browse(
            payment2.id
        ).action_cancel_collection()
        payment2 = self._refresh(payment2)
        self.assertEqual(payment2.approval_state, 'cancelled')
        self.assertEqual(payment2.state, 'cancelled')

    def test_direct_post_blocked_on_collection_payment(self):
        payment = self._create_collection_payment()
        with self.assertRaises(UserError):
            payment.post_payment()

    def test_post_and_set_journal_account_blocked(self):
        payment = self._create_collection_payment()
        with self.assertRaises(UserError):
            payment.post()
        with self.assertRaises(UserError):
            payment.set_journal_account()

    def test_internal_transfer_not_forced_into_approval(self):
        dest = self.env['account.journal'].sudo().search([
            ('type', 'in', ('bank', 'cash')),
            ('company_id', '=', self.env.company.id),
            ('id', '!=', self.journal.id),
        ], limit=1)
        if not dest:
            dest = self.env['account.journal'].sudo().create({
                'name': 'CPA Dest Cash %s' % self.suffix,
                'type': 'cash',
                'code': 'CPAC%s' % self.suffix[:4].upper(),
                'company_id': self.env.company.id,
            })
        method = (
            self.journal.outbound_payment_method_ids[:1]
            or self.journal.inbound_payment_method_ids[:1]
            or self.env['account.payment.method'].search([
                ('code', '=', 'manual'),
            ], limit=1)
        )
        with patch(PATCH_FINALIZE):
            payment = self.Payment.sudo().create({
                'payment_type': 'transfer',
                'amount': 50.0,
                'payment_date': '2026-08-23',
                'journal_id': self.journal.id,
                'destination_journal_id': dest.id,
                'payment_method_id': method.id if method else False,
            })
        self.assertFalse(payment.requires_approval)


@tagged('post_install', '-at_install')
class TestRegisterPaymentToSop(CustomerPaymentApprovalCommon):
    """Register Payment wizards must produce draft payments for the SOP."""

    def _register_from_invoice(self, invoice, payment_type='inbound'):
        ctx = {
            'active_model': 'account.move',
            'active_ids': invoice.ids,
            'active_id': invoice.id,
        }
        Payment = self.Payment.sudo().with_context(**ctx)
        vals = Payment.default_get([
            'payment_type', 'partner_type', 'partner_id', 'amount',
            'currency_id', 'invoice_ids', 'communication',
        ])
        method = self._payment_method(payment_type)
        vals.update({
            'payment_date': '2026-08-23',
            'journal_id': self.journal.id,
            'payment_method_id': method.id if method else False,
        })
        return Payment.create(vals)

    def test_invoice_wizard_creates_draft_for_approval(self):
        invoice = self._create_posted_invoice(self.partner, 'out_invoice')
        payment = self._register_from_invoice(invoice, 'inbound')
        self.assertTrue(payment.requires_approval)
        self.assertEqual(payment.approval_state, 'draft')
        self.assertEqual(payment.state, 'draft')
        self.assertIn(invoice, payment.invoice_ids)

        action = payment.action_register_draft_for_approval()
        self.assertEqual(action['res_model'], 'account.payment')
        self.assertEqual(action['res_id'], payment.id)
        self.assertEqual(self._refresh(payment).state, 'draft')

    def test_bill_wizard_creates_draft_for_approval(self):
        vendor = self._create_vendor()
        bill = self._create_posted_invoice(vendor, 'in_invoice')
        payment = self._register_from_invoice(bill, 'outbound')
        self.assertTrue(payment.requires_approval)
        self.assertEqual(payment.partner_type, 'supplier')
        self.assertEqual(payment.approval_state, 'draft')
        self.assertEqual(payment.state, 'draft')
        self.assertIn(bill, payment.invoice_ids)

    def test_multi_invoice_wizard_creates_draft_with_allocation(self):
        invoice = self._create_posted_invoice(self.partner, 'out_invoice')
        method = self._payment_method('inbound')
        wizard = self.env['account.custom.payment.register'].sudo().with_context(
            active_model='account.move',
            active_ids=invoice.ids,
            default_invoice_type='out_invoice',
        ).create({
            'payment_date': '2026-08-23',
            'journal_id': self.journal.id,
            'payment_method_id': method.id if method else False,
            'invoice_ids': [(6, 0, invoice.ids)],
            'invoice_type': 'out_invoice',
            'partner_id': self.partner.id,
            'group_payment': True,
            'payment_amount': invoice.amount_residual,
            'credit_account': self.partner.customer_advance_account_id.id,
            'register_line_ids': [(0, 0, {
                'move_id': invoice.id,
                'amount_payment': invoice.amount_residual,
            })],
        })
        action = wizard.create_payments()
        payments = self.Payment.sudo().search(action['domain'])
        self.assertTrue(payments)
        for payment in payments:
            self.assertTrue(payment.requires_approval)
            self.assertEqual(payment.approval_state, 'draft')
            self.assertEqual(payment.state, 'draft')
            self.assertEqual(len(payment.payment_line_ids), 1)
            self.assertEqual(
                payment.payment_line_ids.move_id, invoice,
            )
            self.assertAlmostEqual(
                payment.payment_line_ids.amount, invoice.amount_residual, 2,
            )

    def test_standard_register_wizard_creates_draft(self):
        invoice = self._create_posted_invoice(self.partner, 'out_invoice')
        method = self._payment_method('inbound')
        wizard = self.env['account.payment.register'].sudo().with_context(
            active_model='account.move',
            active_ids=invoice.ids,
        ).create({
            'payment_date': '2026-08-23',
            'journal_id': self.journal.id,
            'payment_method_id': method.id if method else False,
            'invoice_ids': [(6, 0, invoice.ids)],
            'group_payment': True,
        })
        action = wizard.create_payments()
        payments = self.Payment.sudo().search(action['domain'])
        self.assertTrue(payments)
        self.assertTrue(all(p.requires_approval for p in payments))
        self.assertTrue(all(p.state == 'draft' for p in payments))
