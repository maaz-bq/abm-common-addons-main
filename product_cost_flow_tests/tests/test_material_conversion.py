# -*- coding: utf-8 -*-
"""Material conversion (single.line.mo2) cost behaviour.

Full SLMO action_done needs WIP accounts, scrap locations, conversion standards.
These tests exercise the same averaging + stock-move pattern used at the end of
action_done, which is the cost-critical part of material conversion.
"""
from odoo.tests.common import tagged

from .common import ProductCostFlowCommon, round3


@tagged('post_install', '-at_install', 'product_cost_flow')
class TestMaterialConversion(ProductCostFlowCommon):

    def _simulate_fg_receipt_from_conversion(self, product, fg_qty, cost_price):
        """Mirror single_line_mo2 FG stock-in + other_cost average."""
        production_location = self.env['stock.location'].search([
            ('usage', '=', 'production'),
        ], limit=1)
        if not production_location:
            production_location = self.env['stock.location'].create({
                'name': 'PCF Production',
                'usage': 'production',
            })

        move = self.env['stock.move'].create({
            'name': 'PCF Material Conversion FG',
            'product_id': product.id,
            'product_uom': product.uom_id.id,
            'product_uom_qty': fg_qty,
            'location_id': production_location.id,
            'location_dest_id': self.stock_location.id,
            'price_unit': cost_price,
            'quantity_done': fg_qty,
        })
        move._action_done()
        self.assertEqual(move.state, 'done')

        # Same as single_line_mo2.action_done after FG move
        all_internal_total_qty = sum(self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ]).mapped('quantity'))
        if move.state == 'done':
            all_internal_total_qty -= fg_qty

        product.other_cost = self.env['stock.picking']._average_other_cost(
            product.other_cost,
            all_internal_total_qty,
            move.other_cost,  # typically 0 on FG create
            fg_qty,
        )
        stock_rows = self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ])
        for row in stock_rows:
            row._set_other_cost_on_stock_quant(product.other_cost)
        return move

    def test_fg_with_existing_other_cost_dilutes_when_move_other_cost_zero(self):
        product = self._create_product(standard_price=100.0, other_cost=47.640)
        qty_before = 1000.0
        self._seed_internal_stock(product, qty_before, unit_cost=100.0, other_cost=47.640)

        fg_qty = 200.0
        # RM other_cost already folded into cost_price (see formula tests)
        cost_price = 90.0
        move = self._simulate_fg_receipt_from_conversion(product, fg_qty, cost_price)

        self.assertAlmostEqual(move.other_cost or 0.0, 0.0, places=3)
        expected = round3((47.640 * qty_before + 0.0) / (qty_before + fg_qty))
        self._assert_product_other_cost(product, expected)
        self.assertAlmostEqual(
            self._other_cost_pool(product),
            47.640 * qty_before,
            places=2)

    def test_fg_cost_price_drives_standard_price_avco(self):
        product = self._create_product(standard_price=100.0, other_cost=0.0)
        self._seed_internal_stock(product, 100.0, unit_cost=100.0, other_cost=0.0)
        self._simulate_fg_receipt_from_conversion(product, 50.0, cost_price=80.0)
        product.invalidate_cache()
        expected_std = ((100.0 * 100.0) + (80.0 * 50.0)) / 150.0
        self.assertAlmostEqual(product.standard_price, expected_std, places=2)

    def test_rm_other_cost_folded_into_fg_unit_not_into_fg_other_cost_field(self):
        """Document conversion costing rule used by action_rm_calculate."""
        fg_qty = 10.0
        rm_std = 100.0
        rm_oc = 20.0
        rm_qty = 5.0
        cost_price = round(((rm_std + rm_oc) * rm_qty) / fg_qty, 2)
        self.assertEqual(cost_price, 60.0)

        product = self._create_product(standard_price=50.0, other_cost=10.0)
        self._seed_internal_stock(product, 20.0, unit_cost=50.0, other_cost=10.0)
        self._simulate_fg_receipt_from_conversion(product, fg_qty, cost_price)

        # other_cost diluted with move OC 0 — RM OC did not land on product.other_cost
        expected_oc = round3((10.0 * 20.0) / (20.0 + fg_qty))
        self._assert_product_other_cost(product, expected_oc)
