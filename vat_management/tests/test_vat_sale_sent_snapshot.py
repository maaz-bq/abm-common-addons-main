# -*- coding: utf-8 -*-

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSaleSentSnapshot(TransactionCase):

    def test_mark_sent_ok_stores_unit_price(self):
        State = self.env['vat.sync.state']
        line = self.env['stock.move.line'].search([
            ('sale_sync_ok', '=', True),
            ('qty_done', '>', 0),
        ], limit=1)
        if not line:
            self.skipTest('No sale_sync_ok move line in database.')
        state = State.sudo().search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', '=', line.id),
            ('status', '=', 'sent_ok'),
        ], limit=1)
        if not state:
            state = State.sudo().create({
                'target': 'sale',
                'res_model': 'stock.move.line',
                'res_id': line.id,
                'status': 'pending',
            })
        row = {
            'ORDERNO': line.picking_id.name or 'TEST-ORD',
            'PRODUCT_CODE': 'SNAP-TEST-CODE',
            'UNIT_PRICE': 123.45,
            'PRODUCT_QTY': 2.0,
        }
        state.mark_sent_ok(row)
        self.assertTrue(state.sent_price_snapshot)
        self.assertEqual(state.sent_unit_price, 123.45)
        self.assertEqual(state.sent_product_qty, 2.0)
        self.assertEqual(state.sent_line_amount, 246.90)

    def test_move_line_display_uses_snapshot_not_list_price(self):
        State = self.env['vat.sync.state']
        line = self.env['stock.move.line'].search([
            ('qty_done', '>', 0),
            ('product_id', '!=', False),
            ('picking_id.state', '=', 'done'),
        ], limit=1)
        if not line:
            self.skipTest('No move line in database.')
        product = line.product_id
        state = State.sudo().create({
            'target': 'sale',
            'res_model': 'stock.move.line',
            'res_id': line.id,
            'status': 'pending',
        })
        row = {
            'ORDERNO': line.picking_id.name or 'TEST-ORD',
            'PRODUCT_CODE': 'SNAP-TEST-CODE-2',
            'UNIT_PRICE': 99.99,
            'PRODUCT_QTY': 1.0,
        }
        line.sudo().write({'sale_sync_ok': True})
        state.mark_sent_ok(row)
        product.sudo().write({'list_price': product.list_price + 5000.0})
        line.invalidate_cache()
        self.assertEqual(line.vat_sale_sent_unit_price, 99.99)
        self.assertEqual(line.vat_sale_sent_amount, 99.99)

    def test_move_line_no_mapper_fallback_without_snapshot(self):
        State = self.env['vat.sync.state']
        line = self.env['stock.move.line'].search([
            ('qty_done', '>', 0),
            ('picking_id.picking_type_id.code', '=', 'outgoing'),
        ], limit=1)
        if not line:
            self.skipTest('No delivery move line in database.')
        State.sudo().create({
            'target': 'sale',
            'res_model': 'stock.move.line',
            'res_id': line.id,
            'status': 'sent_ok',
            'sent_price_snapshot': False,
        })
        line.sudo().write({'sale_sync_ok': True})
        line.invalidate_cache()
        self.assertEqual(line.vat_sale_sent_unit_price, 0.0)
        self.assertEqual(line.vat_sale_sent_amount, 0.0)
