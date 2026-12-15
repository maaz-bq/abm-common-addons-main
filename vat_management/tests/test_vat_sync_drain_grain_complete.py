# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSyncDrainGrainComplete(TransactionCase):

    def setUp(self):
        super(TestVatSyncDrainGrainComplete, self).setUp()
        self.env['vat.api.config'].search([('active', '=', True)]).write({'active': False})
        self.config = self.env['vat.api.config'].create({
            'name': 'Grain drain test',
            'active': True,
            'sync_phase2_enabled': True,
            'auto_sync_enabled': False,
            'sync_grain_complete_qty': True,
            'sync_hold_incomplete_grain': True,
            'sync_ok_requires_grain_qty_match': True,
            'sync_phase2_grain_states': False,
        })
        self.env['vat.sync.gate'].init_gates()
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        self._code_key = wizard._vat_sale_product_code_key

    def _eligible_wizard(self):
        return self.env['vat.data.send.wizard'].sudo().new({
            'target_model': 'sale',
            'sale_date_from': False,
            'sale_date_to': False,
        })

    def _line_send_eligible(self, line):
        return self._eligible_wizard()._record_matches_send_eligibility(
            line, exclude_synced=False,
        )

    def _sale_grain_lines(self, min_lines=2):
        """Find one recent FG sale grain with multiple qty_done lines."""
        MoveLine = self.env['stock.move.line'].sudo()
        wizard = self._eligible_wizard()
        self.env.cr.execute(
            """
            SELECT sml.picking_id, sml.product_id, COUNT(sml.id) AS cnt
            FROM stock_move_line sml
            JOIN stock_picking sp ON sp.id = sml.picking_id
            JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
            JOIN (
                SELECT picking_id
                FROM stock_move_line
                WHERE qty_done > 0
                GROUP BY picking_id
                HAVING COUNT(id) <= 40
            ) small_pick ON small_pick.picking_id = sml.picking_id
            WHERE sp.state = 'done'
              AND spt.code = 'outgoing'
              AND sml.qty_done > 0
              AND sml.product_id IS NOT NULL
              AND sp.sale_id IS NOT NULL
            GROUP BY sml.picking_id, sml.product_id
            HAVING COUNT(sml.id) >= %s
            ORDER BY sml.picking_id DESC
            LIMIT 40
            """,
            (min_lines,),
        )
        for picking_id, product_id, _cnt in self.env.cr.fetchall():
            lines = wizard._vat_sale_move_lines_same_row(
                MoveLine.search([
                    ('picking_id', '=', picking_id),
                    ('product_id', '=', product_id),
                    ('qty_done', '>', 0),
                ]),
                product=MoveLine.env['product.product'].browse(product_id),
            )
            lines = lines.filtered(
                lambda line: (
                    wizard._vat_product_is_finished_goods(line.product_id)
                    and self._line_send_eligible(line)
                )
            )
            if len(lines) >= min_lines:
                return lines
        return MoveLine.browse()

    def test_posted_qty_matches_grain_helper(self):
        lines = self._sale_grain_lines(min_lines=1)
        if not lines:
            self.skipTest('No eligible sale grain.')
        wizard = self._eligible_wizard()
        row = wizard._prepare_sale_row_for_move_line_group(lines)
        Grain = self.env['vat.transaction.grain']
        self.assertTrue(Grain.posted_qty_matches_grain('sale', row, lines))

    def test_drain_posts_full_grain_qty_with_subset_states(self):
        lines = self._sale_grain_lines(min_lines=2)
        if len(lines) < 2:
            self.skipTest('No multi-line FG sale grain in database.')
        self.config.sync_hold_incomplete_grain = False
        subset = lines[0]
        full_qty = sum(lines.mapped('qty_done'))
        self.env['vat.sync.state'].search([('target', '=', 'sale')]).unlink()
        self.env['vat.sync.state'].upsert_from_records('sale', [subset.id])
        for line in lines:
            line.write({'sale_sync_ok': False})
        captured = []

        def fake_send(_gateway, target, rows, wait=True):
            captured.extend(rows)
            return {'success': True, 'request_id': 'grain-test', 'api_code': ''}

        run = self.env['vat.sync.drain.run'].create({
            'target': 'sale',
            'populate_limit': -1,
        })
        with patch.object(
            type(self.env['vat.sync.state']),
            '_retire_states_outside_send_domain',
            return_value=self.env['vat.sync.state'].browse(),
        ), patch.object(
            type(self.env['vat.api.gateway']),
            'send_rows_phase2',
            autospec=True,
        ) as send:
            send.side_effect = fake_send
            run._execute_drain()
        self.assertTrue(captured, 'Expected at least one POST row.')
        self.assertAlmostEqual(
            float(captured[0].get('PRODUCT_QTY') or 0.0),
            full_qty,
            places=2,
        )

    def test_incomplete_grain_hold_when_line_states_missing(self):
        lines = self._sale_grain_lines(min_lines=2)
        if len(lines) < 2:
            self.skipTest('No multi-line FG sale grain in database.')
        self.env['vat.sync.state'].search([('target', '=', 'sale')]).unlink()
        state = self.env['vat.sync.state'].upsert_from_records('sale', [lines[0].id])
        run = self.env['vat.sync.drain.run'].create({
            'target': 'sale',
            'populate_limit': -1,
        })
        with patch.object(
            type(self.env['vat.sync.state']),
            '_retire_states_outside_send_domain',
            return_value=self.env['vat.sync.state'].browse(),
        ), patch.object(
            type(self.env['vat.api.gateway']),
            'send_rows_phase2',
            autospec=True,
        ) as send:
            run._execute_drain()
            send.assert_not_called()
        state.refresh()
        self.assertEqual(state.status, 'held')
        self.assertEqual(state.hold_code, 'H-INCOMPLETE-GRAIN')

    def test_sync_ok_skipped_when_posted_qty_mismatch(self):
        line = self._sale_grain_lines(min_lines=1)[:1]
        if not line:
            self.skipTest('No eligible sale move line.')
        wizard = self._eligible_wizard()
        try:
            row = wizard._prepare_sale_row(line)
        except Exception:
            self.skipTest('Line not mappable for sale.')
        state = self.env['vat.sync.state'].upsert_from_records('sale', [line.id])
        line.write({'sale_sync_ok': False})
        bad_row = dict(row)
        bad_row['PRODUCT_QTY'] = float(bad_row.get('PRODUCT_QTY') or 0.0) * 0.5
        state.mark_sent_ok(bad_row, request_id='mismatch')
        self.assertFalse(line.sale_sync_ok)

    def test_grain_state_populate_when_flag_on(self):
        self.config.sync_phase2_grain_states = True
        line = self._sale_grain_lines(min_lines=1)[:1]
        if not line:
            self.skipTest('No eligible sale move line.')
        code = self._code_key(line)
        if not code:
            self.skipTest('No product code.')
        state = self.env['vat.sync.state'].upsert_scoped_records(
            'sale', 'stock.picking', [line.picking_id.id], sub_key=code,
        )
        self.assertEqual(state.res_model, 'stock.picking')
        self.assertEqual(state.sub_key, code)