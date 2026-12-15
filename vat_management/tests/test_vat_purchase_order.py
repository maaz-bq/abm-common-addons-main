# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatPurchaseOrder(TransactionCase):

    def setUp(self):
        super().setUp()
        self.vat_manager = self.env.ref('base.user_admin')
        self.vat_manager.groups_id = [(4, self.env.ref('vat_management.group_vat_manager').id)]
        self.order = self.env['purchase.order'].search([
            ('state', 'in', ('purchase', 'done')),
        ], limit=1)

    def test_non_manager_cannot_set_eligible(self):
        if not self.order:
            self.skipTest('No confirmed purchase order in database.')
        user = self.env['res.users'].create({
            'name': 'VAT PO Test User',
            'login': 'vat_po_test_user_%s' % self.env.cr.dbname,
            'groups_id': [(6, 0, [self.env.ref('purchase.group_purchase_user').id])],
        })
        order = self.order.with_user(user)
        with self.assertRaises(UserError):
            order.write({'vat_api_eligible': True})

    def test_eligible_requires_confirmed_state(self):
        if not self.order:
            self.skipTest('No confirmed purchase order in database.')
        draft = self.env['purchase.order'].search([('state', '=', 'draft')], limit=1)
        if not draft:
            self.skipTest('No draft purchase order in database.')
        order = draft.with_user(self.vat_manager)
        with self.assertRaises(UserError):
            order.write({'vat_api_eligible': True})

    def test_schedule_purchase_skipped_when_not_eligible(self):
        if not self.order:
            self.skipTest('No confirmed purchase order in database.')
        order = self.order.with_user(self.vat_manager)
        order.write({'vat_api_eligible': False})
        with patch.object(type(self.env['vat.api.gateway']), 'schedule') as schedule:
            order.write({'partner_ref': order.partner_ref or 'vat-test-ref'})
            entities = [call.args[0] for call in schedule.call_args_list]
            self.assertNotIn('purchase', entities)

    def test_schedule_purchase_not_called_from_po_when_eligible(self):
        if not self.order:
            self.skipTest('No confirmed purchase order in database.')
        order = self.order.with_user(self.vat_manager)
        order.write({'vat_api_eligible': True})
        with patch.object(type(self.env['vat.api.gateway']), 'schedule') as schedule:
            order.write({'partner_ref': order.partner_ref or 'vat-test-ref-eligible'})
            entities = [call.args[0] for call in schedule.call_args_list]
            self.assertNotIn('purchase', entities)

    def test_purchase_wizard_domain_uses_receipt_move_lines(self):
        wizard = self.env['vat.data.send.wizard'].new({
            'target_model': 'purchase',
            'sale_date_from': fields.Date.today(),
            'sale_date_to': fields.Date.today(),
        })
        model_name, domain = wizard._get_source_model_and_domain()
        self.assertEqual(model_name, 'stock.move.line')
        self.assertIn(('picking_id.vat_api_eligible', '=', True), domain)
        self.assertIn(('purchase_sync_ok', '=', False), domain)

    def test_vat_details_editable_when_locked(self):
        locked = self.env['purchase.order'].search([('state', '=', 'done')], limit=1)
        if not locked:
            self.skipTest('No locked purchase order in database.')
        order = locked.with_user(self.vat_manager)
        order.write({
            'amtexamvat': 11.5,
            'atv_value': 2.0,
            'vat_amt': 3.0,
            'sd_value': 4.0,
            'ait_value': 5.0,
            'cd_value': 6.0,
            'rd_value': 7.0,
            'cfduties': 8.0,
        })
        self.assertAlmostEqual(order.amtexamvat, 11.5)
        self.assertAlmostEqual(order.cfduties, 8.0)

    def test_vat_details_hidden_from_non_manager(self):
        if not self.order:
            self.skipTest('No confirmed purchase order in database.')
        user = self.env['res.users'].create({
            'name': 'VAT PO Detail User',
            'login': 'vat_po_detail_user_%s' % self.env.cr.dbname,
            'groups_id': [(6, 0, [self.env.ref('purchase.group_purchase_user').id])],
        })
        fields_get = self.order.with_user(user).fields_get(['amtexamvat', 'vat_amt'])
        self.assertNotIn('amtexamvat', fields_get)
        self.assertNotIn('vat_amt', fields_get)
