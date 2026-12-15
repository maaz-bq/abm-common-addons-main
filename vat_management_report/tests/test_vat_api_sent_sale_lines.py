# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management_report')
class TestVatApiSentSaleLines(TransactionCase):

    def test_sent_report_uses_sync_state_snapshot(self):
        line = self.env['stock.move.line'].search([
            ('sale_sync_ok', '=', True),
            ('picking_id.vat_api_sent', '=', True),
            ('qty_done', '>', 0),
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'outgoing'),
        ], limit=1)
        if not line:
            self.skipTest('No vat_api_sent sale sync line.')
        state = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', '=', line.id),
            ('status', '=', 'sent_ok'),
        ], limit=1)
        if not state:
            self.skipTest('No sale sync state on move line.')
        picking = line.picking_id
        mixin = self.env['vat.sale.syncstate.grain.report.mixin']
        product_code = mixin._product_code_for_line(line)
        report_wizard = self.env['vat.api.sent.sale.lines.report.wizard'].create({
            'date_from': picking.date_done.date(),
            'date_to': picking.date_done.date(),
        })
        payload = report_wizard.build_report_payload()
        rows = [
            row for row in payload['details']
            if row['orderno'] == picking.name and row['product_code'] == product_code
        ]
        self.assertTrue(rows)
        row = rows[0]
        grain_states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', picking.move_line_ids.filtered(
                lambda ml: mixin._product_code_for_line(ml) == product_code
            ).ids),
        ])
        group_lines = picking.move_line_ids.filtered(
            lambda ml: mixin._product_code_for_line(ml) == product_code
        )
        exp_qty, exp_price, exp_total = mixin._grain_sent_snapshot(
            picking, product_code, group_lines=group_lines,
        )
        self.assertEqual(row['quantity'], exp_qty)
        self.assertEqual(row['list_price'], exp_price)
        self.assertEqual(row['total'], exp_total)

    def test_sent_report_qty_from_sync_state_not_qty_done(self):
        """Quantity must not fall back to move line qty_done when snapshots differ."""
        line = self.env['stock.move.line'].search([
            ('sale_sync_ok', '=', True),
            ('picking_id.vat_api_sent', '=', True),
            ('qty_done', '>', 0),
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'outgoing'),
        ], limit=1)
        if not line:
            self.skipTest('No vat_api_sent sale sync line.')
        state = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', '=', line.id),
            ('status', '=', 'sent_ok'),
            ('sent_price_snapshot', '=', True),
        ], limit=1)
        if not state or not state.sent_product_qty:
            self.skipTest('No sent price snapshot on sync state.')
        picking = line.picking_id
        mixin = self.env['vat.sale.syncstate.grain.report.mixin']
        product_code = mixin._product_code_for_line(line)
        grain_lines = picking.move_line_ids.filtered(
            lambda ml: mixin._product_code_for_line(ml) == product_code
        )
        grain_states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', grain_lines.ids),
        ])
        done_qty = sum(grain_lines.mapped('qty_done'))
        if done_qty == state.sent_product_qty:
            self.skipTest(
                'qty_done matches snapshot on sample; no move-line fallback to prove.',
            )
        report_wizard = self.env['vat.api.sent.sale.lines.report.wizard'].create({
            'date_from': picking.date_done.date(),
            'date_to': picking.date_done.date(),
        })
        rows = [
            row for row in report_wizard.build_report_payload()['details']
            if row['orderno'] == picking.name and row['product_code'] == product_code
        ]
        self.assertTrue(rows)
        row_qty = rows[0]['quantity']
        if done_qty != state.sent_product_qty:
            self.assertEqual(
                row_qty,
                mixin._aggregate_sent_snapshot(
                    grain_states,
                    group_lines=grain_lines,
                )[0],
            )
            self.assertNotEqual(row_qty, done_qty)

    def test_aggregate_ignores_zero_snapshots_on_sibling_lines(self):
        """Duplicated grain snapshots + empty sibling states must not multiply qty."""
        picking = self.env['stock.picking'].search([
            ('name', '=', 'WH/OUT/180252'),
            ('state', '=', 'done'),
        ], limit=1)
        if not picking:
            self.skipTest('WH/OUT/180252 not in database.')
        mixin = self.env['vat.sale.syncstate.grain.report.mixin']
        line = picking.move_line_ids.filtered(lambda ml: ml.sale_sync_ok and ml.qty_done)[:1]
        if not line:
            self.skipTest('No synced lines on WH/OUT/180252.')
        product_code = mixin._product_code_for_line(line)
        group_lines = picking.move_line_ids.filtered(
            lambda ml: mixin._product_code_for_line(ml) == product_code and ml.qty_done
        )
        grain_states = self.env['vat.sync.state'].sudo().search([
            ('target', '=', 'sale'),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', group_lines.ids),
        ])
        snap_count = len(grain_states.filtered('sent_price_snapshot'))
        if snap_count < 2:
            self.skipTest('Need multiple snapshotted states on WH/OUT/180252.')
        qty, _price, total = mixin._aggregate_sent_snapshot(
            grain_states,
            group_lines=group_lines,
        )
        self.assertEqual(qty, 15.0)
        self.assertEqual(total, 36000.0)
