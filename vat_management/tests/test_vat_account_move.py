# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatAccountMove(TransactionCase):

    def setUp(self):
        super().setUp()
        self.vat_manager = self.env.ref('base.user_admin')
        self.vat_manager.groups_id = [(4, self.env.ref('vat_management.group_vat_manager').id)]
        self.move = self.env['account.move'].search([('state', '=', 'posted')], limit=1)

    def test_vat_sent_requires_eligible(self):
        if not self.move:
            self.skipTest('No posted journal entry in database.')
        move = self.move.with_user(self.vat_manager)
        move.write({'vat_api_eligible': False, 'vat_api_sent': False})
        with self.assertRaises(UserError):
            move.write({'vat_api_sent': True})

    def test_non_manager_cannot_set_eligible(self):
        if not self.move:
            self.skipTest('No posted journal entry in database.')
        user = self.env['res.users'].create({
            'name': 'VAT Test User',
            'login': 'vat_test_user_%s' % self.env.cr.dbname,
            'groups_id': [(6, 0, [self.env.ref('account.group_account_invoice').id])],
        })
        move = self.move.with_user(user)
        with self.assertRaises(UserError):
            move.write({'vat_api_eligible': True})
