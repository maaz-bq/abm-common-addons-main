# -*- coding: utf-8 -*-

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatPickingSent(TransactionCase):

    def setUp(self):
        super().setUp()
        self.vat_manager = self.env.ref('base.user_admin')
        self.vat_manager.groups_id = [(4, self.env.ref('vat_management.group_vat_manager').id)]
        self.picking = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'outgoing'),
            ('state', '=', 'done'),
            ('move_lines.sale_line_id', '!=', False),
        ], limit=1)

    def test_vat_api_sent_blocks_unmark_eligible(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self.picking.with_user(self.vat_manager)
        picking.write({'vat_api_eligible': True, 'vat_api_sent': True})
        with self.assertRaises(UserError):
            picking.write({'vat_api_eligible': False})

    def test_recompute_vat_api_sent_from_move_lines(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self.picking.with_user(self.vat_manager)
        picking.write({'vat_api_eligible': True, 'vat_api_sent': False})
        lines = picking._vat_tracked_sale_move_lines()
        if not lines:
            self.skipTest('No FG SALESINFO lines on delivery.')
        lines.write({'sale_sync_ok': False})
        picking._vat_recompute_vat_api_sent()
        self.assertFalse(picking.vat_api_sent)
        lines.write({'sale_sync_ok': True})
        picking._vat_recompute_vat_api_sent()
        self.assertTrue(picking.vat_api_sent)

    def test_cannot_clear_vat_api_sent_without_testing_context(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self.picking.with_user(self.vat_manager)
        picking.write({
            'vat_api_eligible': True,
            'vat_api_sent': True,
        })
        with self.assertRaises(UserError):
            picking.write({'vat_api_sent': False})
