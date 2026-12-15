# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatStockPicking(TransactionCase):

    def setUp(self):
        super().setUp()
        self.vat_manager = self.env.ref('base.user_admin')
        self.vat_manager.groups_id = [(4, self.env.ref('vat_management.group_vat_manager').id)]
        self.picking = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'outgoing'),
            ('state', '=', 'done'),
            ('move_lines.sale_line_id', '!=', False),
        ], limit=1)

    def test_non_manager_cannot_set_eligible(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        user = self.env['res.users'].create({
            'name': 'VAT Picking Test User',
            'login': 'vat_picking_test_user_%s' % self.env.cr.dbname,
            'groups_id': [(6, 0, [self.env.ref('stock.group_stock_user').id])],
        })
        picking = self.env['stock.picking'].browse(self.picking.id).with_user(user)
        with self.assertRaises((UserError, AccessError)):
            picking.write({'vat_api_eligible': True})

    def test_eligible_requires_done_state(self):
        open_picking = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'outgoing'),
            ('state', 'not in', ('done', 'cancel')),
        ], limit=1)
        if not open_picking:
            self.skipTest('No open outgoing delivery in database.')
        picking = open_picking.with_user(self.vat_manager)
        with self.assertRaises(UserError):
            picking.write({'vat_api_eligible': True})

    def test_schedule_sale_skipped_when_not_eligible(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self.picking.with_user(self.vat_manager)
        picking.write({'vat_api_eligible': False})
        with patch.object(type(self.env['vat.api.gateway']), 'schedule') as schedule:
            picking.write({'note': picking.note or 'vat-picking-test'})
            entities = [call.args[0] for call in schedule.call_args_list]
            self.assertNotIn('sale', entities)
            self.assertNotIn('credit_note', entities)

    def test_sale_wizard_domain_uses_eligible_picking(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        model_name, domain = wizard._get_source_model_and_domain()
        self.assertEqual(model_name, 'stock.move.line')
        self.assertIn(('picking_id.vat_api_eligible', '=', True), domain)
        self.assertIn(('qty_done', '>', 0), domain)
        self.assertIn(('sale_sync_ok', '=', False), domain)
        self.assertIn(
            ('product_id.product_tmpl_id.product_tags_ids.vat_finished_goods', '=', True),
            domain,
        )

    def test_sale_move_line_domain_filters_picking_date_done(self):
        SaleDelivery = self.env['vat.sale.delivery']
        domain = SaleDelivery.sale_move_line_domain(
            date_from='2026-11-01',
            date_to='2026-11-30',
        )
        bounds = SaleDelivery._delivery_date_done_bounds(
            '2026-11-01', '2026-11-30',
        )
        self.assertIn(('picking_id.date_done', '>=', bounds[0]), domain)
        self.assertIn(('picking_id.date_done', '<=', bounds[1]), domain)

    def test_sale_move_line_domain_excludes_synced(self):
        domain = self.env['vat.sale.delivery'].sale_move_line_domain()
        self.assertIn(('sale_sync_ok', '=', False), domain)
        self.assertIn(
            ('product_id.product_tmpl_id.product_tags_ids.vat_finished_goods', '=', True),
            domain,
        )

    def test_picking_eligible_does_not_mirror_invoice_eligible(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        sale_lines = self.picking.move_lines.filtered('sale_line_id').mapped('sale_line_id')
        invoices = sale_lines.mapped('order_id.invoice_ids').filtered(
            lambda move: move.state == 'posted' and move.type == 'out_invoice'
        )
        if not invoices:
            self.skipTest('No posted customer invoice linked to delivery.')
        invoices.with_user(self.vat_manager).write({
            'vat_api_eligible': False,
            'vat_api_sent': False,
        })
        self.picking.with_user(self.vat_manager).write({'vat_api_eligible': True})
        self.assertFalse(any(invoices.mapped('vat_api_eligible')))
