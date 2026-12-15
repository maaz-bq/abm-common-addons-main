# -*- coding: utf-8 -*-
from odoo import fields
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipPayment(FlagshipTestCommon):

    def setUp(self):
        super(TestFlagshipPayment, self).setUp()
        journal = self._cash_journal_for_company(self.company)
        partner = self.partner_customer.sudo()
        Account = self.env['account.account'].sudo()
        domain = [
            ('company_id', '=', self.company.id),
            ('deprecated', '=', False),
        ]
        credit = False
        if 'customer_advance_account_id' in partner._fields:
            adv = partner.customer_advance_account_id
            if adv and not adv.deprecated:
                credit = adv
        if not credit and partner.property_account_receivable_id and not partner.property_account_receivable_id.deprecated:
            credit = partner.property_account_receivable_id
        if not credit:
            credit = Account.search(domain + [('user_type_id.type', '=', 'receivable')], limit=1)
        if not credit:
            credit = Account.search(domain, limit=1)
        self.assertTrue(credit, 'Need a receivable/advance account for payment tests')
        self.shop_cumilla.sudo().write({
            'payment_journal_id': journal.id,
            'payment_credit_account_id': credit.id,
        })

    def test_shop_user_can_read_journal_payment_methods(self):
        journal = self.shop_cumilla.payment_journal_id
        self.assertTrue(journal.inbound_payment_method_ids)
        method = journal.inbound_payment_method_ids[0]
        data = self.env['account.payment.method'].with_user(
            self.user_cumilla,
        ).browse(method.id).read(['name', 'payment_type'])
        self.assertEqual(data[0]['name'], method.name)

    def test_flagship_payment_never_requires_collection_approval(self):
        Payment = self.env['account.payment']
        self.assertFalse(Payment._should_require_collection_approval({
            'is_flagship_payment': True,
            'payment_type': 'inbound',
            'partner_type': 'customer',
        }))

    def test_shop_user_can_create_payment_draft(self):
        partner = self.partner_customer
        payment = self.env['account.payment'].with_user(
            self.user_cumilla,
        ).with_context(flagship_payment_form=True).create({
            'partner_id': partner.id,
            'amount': 50.0,
            'payment_date': fields.Date.today(),
        })
        self.assertTrue(payment.is_flagship_payment)
        self.assertEqual(payment.state, 'draft')

    def test_flagship_payment_skips_approval_and_posts(self):
        partner = self.partner_customer
        Payment = self.env['account.payment'].with_user(self.user_cumilla)
        payment = Payment.with_context(flagship_payment_form=True).create({
            'partner_id': partner.id,
            'amount': 100.0,
            'payment_date': fields.Date.today(),
        })
        if 'requires_approval' in payment._fields:
            self.assertFalse(payment.requires_approval)
        self.assertEqual(payment.payment_type, 'inbound')
        self.assertEqual(payment.partner_type, 'customer')
        self.assertEqual(payment.journal_id, self.shop_cumilla.payment_journal_id)
        if payment.state == 'draft':
            payment.action_flagship_register()
        self.assertEqual(payment.state, 'posted')

    def test_flagship_payment_post_button_uses_sudo(self):
        """Standard Confirm/Post must not require account.move create ACL."""
        partner = self.partner_customer
        Payment = self.env['account.payment'].with_user(self.user_cumilla)
        payment = Payment.with_context(flagship_payment_form=True).create({
            'partner_id': partner.id,
            'amount': 75.0,
            'payment_date': fields.Date.today(),
        })
        self.assertEqual(payment.state, 'draft')
        payment.post()
        self.assertEqual(payment.state, 'posted')

    def test_shop_user_cannot_see_non_flagship_customer(self):
        other = self.env['res.partner'].sudo().create({
            'name': 'Non-flagship customer',
            'customer_rank': 1,
            'is_flagship': False,
        })
        found = self.env['res.partner'].with_user(self.user_cumilla).search([
            ('id', '=', other.id),
        ])
        self.assertFalse(found)