# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests.common import tagged

from .common import ProductCostFlowCommon


@tagged('post_install', '-at_install', 'product_cost_flow', 'stock_valuation_dup_fix')
class TestNoDoubleStockValuation(ProductCostFlowCommon):
    """Regression: cost history failures must not re-run _action_done."""

    def test_cost_history_failure_does_not_double_valuation(self):
        product_a = self._create_product(standard_price=10.0)
        product_b = self._create_product(standard_price=20.0)
        self._seed_internal_stock(product_a, 5.0)
        self._seed_internal_stock(product_b, 5.0)

        ProductProduct = type(self.env['product.product'])
        calls = {'n': 0}

        def failing_write(self, product, vals):
            calls['n'] += 1
            raise UserError('simulated cost history failure')

        with patch.object(ProductProduct, '_write_cost_history', failing_write):
            picking = self._create_and_validate_outgoing([
                (product_a, 1.0),
                (product_b, 1.0),
            ])

        self.assertGreaterEqual(calls['n'], 1)
        for move in picking.move_lines:
            svls = self.env['stock.valuation.layer'].search([
                ('stock_move_id', '=', move.id),
            ])
            ams = self.env['account.move'].search([
                ('stock_move_id', '=', move.id),
                ('type', '=', 'entry'),
            ])
            self.assertEqual(len(svls), 1, move.id)
            self.assertEqual(len(ams), 1, move.id)


@tagged('post_install', '-at_install', 'product_cost_flow', 'stock_valuation_dup_fix')
class TestDuplicateValuationCleanup(ProductCostFlowCommon):

    def test_find_and_remove_duplicate_pair(self):
        product = self._create_product(standard_price=15.0)
        self._seed_internal_stock(product, 3.0)
        picking = self._create_and_validate_outgoing([(product, 1.0)])

        move = picking.move_lines[0]
        keep_am = self.env['account.move'].search([
            ('stock_move_id', '=', move.id),
            ('type', '=', 'entry'),
        ], limit=1)
        keep_svl = self.env['stock.valuation.layer'].search([
            ('stock_move_id', '=', move.id),
        ], limit=1)
        self.assertTrue(keep_am and keep_svl)

        dup_svl = keep_svl.copy({'stock_move_id': move.id})
        dup_am = keep_am.copy({
            'name': '/',
            'stock_move_id': move.id,
        })
        dup_am.action_post()

        service = self.env['stock.duplicate.valuation.cleanup']
        rows = service.find_duplicate_rows(
            '2000-01-01 00:00:00',
            '2099-12-31 23:59:59',
            self.company.id,
        )
        match = [r for r in rows if r['stock_move_id'] == move.id]
        self.assertEqual(len(match), 1)
        self.assertEqual(match[0]['remove_move_id'], dup_am.id)

        service.cancel_duplicate_entry(dup_am.id, dup_svl.id)
        self.assertEqual(dup_am.state, 'cancel')
        self.assertTrue(dup_am.exists())
        self.assertTrue(dup_svl.exists())
        self.assertEqual(keep_am.state, 'posted')
        self.assertTrue(keep_svl.exists())

    def test_find_duplicate_with_penny_rounding_difference(self):
        """Duplicates may differ by one currency unit (e.g. BDT 0.01)."""
        product = self._create_product(standard_price=15.0)
        self._seed_internal_stock(product, 3.0)
        picking = self._create_and_validate_outgoing([(product, 1.0)])
        move = picking.move_lines[0]
        keep_am = self.env['account.move'].search([
            ('stock_move_id', '=', move.id),
            ('type', '=', 'entry'),
        ], order='id', limit=1)
        keep_svl = self.env['stock.valuation.layer'].search([
            ('stock_move_id', '=', move.id),
        ], order='id', limit=1)
        dup_svl = keep_svl.copy({'stock_move_id': move.id})
        dup_am = keep_am.copy({'name': '/', 'stock_move_id': move.id})
        dup_am.action_post()
        rounding = self.company.currency_id.rounding or 0.01
        self.env.cr.execute(
            'UPDATE account_move SET amount_total = amount_total + %s WHERE id = %s',
            (rounding, dup_am.id),
        )
        dup_am.invalidate_cache(['amount_total'])

        service = self.env['stock.duplicate.valuation.cleanup']
        rows = service.find_duplicate_rows(
            '2000-01-01 00:00:00', '2099-12-31 23:59:59', self.company.id,
        )
        match = [r for r in rows if r['stock_move_id'] == move.id]
        self.assertEqual(len(match), 1, 'Expected penny-off duplicate in preview')
        self.assertEqual(match[0]['remove_move_id'], dup_am.id)
