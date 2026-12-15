# -*- coding: utf-8 -*-

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatPurchaseSentSnapshot(TransactionCase):

    def test_mark_sent_ok_stores_receive_qty_and_unit_price(self):
        State = self.env['vat.sync.state']
        line = self.env['stock.move.line'].search([
            ('purchase_sync_ok', '=', True),
            ('qty_done', '>', 0),
        ], limit=1)
        if not line:
            self.skipTest('No purchase_sync_ok move line in database.')
        state = State.sudo().search([
            ('target', '=', 'purchase'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', '=', line.id),
            ('status', '=', 'sent_ok'),
        ], limit=1)
        if not state:
            state = State.sudo().create({
                'target': 'purchase',
                'res_model': 'stock.move.line',
                'res_id': line.id,
                'status': 'pending',
            })
        row = {
            'CHALLAN_BENO': line.picking_id.name or 'TEST-RCV',
            'ITEM_CODE': 'PUR-SNAP-CODE',
            'UNIT_PRICE': 200.0,
            'RECEIVE_QTY': 1.0,
        }
        state.mark_sent_ok(row)
        self.assertTrue(state.sent_price_snapshot)
        self.assertEqual(state.sent_unit_price, 200.0)
        self.assertEqual(state.sent_product_qty, 1.0)
        self.assertEqual(state.sent_line_amount, 200.0)

    def test_move_line_no_mapper_fallback_without_snapshot(self):
        State = self.env['vat.sync.state']
        line = self.env['stock.move.line'].search([
            ('qty_done', '>', 0),
            ('picking_id.picking_type_id.code', '=', 'incoming'),
        ], limit=1)
        if not line:
            self.skipTest('No receipt move line in database.')
        State.sudo().create({
            'target': 'purchase',
            'res_model': 'stock.move.line',
            'res_id': line.id,
            'status': 'sent_ok',
            'sent_price_snapshot': False,
        })
        line.sudo().write({'purchase_sync_ok': True})
        line.invalidate_cache()
        self.assertEqual(line.vat_purchase_sent_unit_price, 0.0)
        self.assertEqual(line.vat_purchase_sent_amount, 0.0)