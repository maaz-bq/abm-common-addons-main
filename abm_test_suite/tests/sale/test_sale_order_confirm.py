# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleOrderConfirm(SaleFlowCommon):
    """SO confirm: picking, branch location, reserve stock, cost snapshots."""

    def test_confirm_creates_picking_and_reserves_stock(self):
        product = self._create_product(standard_price=100.0, other_cost=20.0)
        self._seed_internal_stock(product, 20.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
            'price_unit': 150.0,
        }])
        self._confirm_so(so)

        self.assertTrue(so.picking_ids, 'Expected delivery picking after confirm')
        self.assertTrue(so.is_reserved_stock)
        line = so.order_line
        self.assertAlmostEqual(line.order_reserve_stock, 10.0)
        self.assertEqual(so.state, 'done')

    def test_confirm_sets_branch_location_on_picking(self):
        product = self._create_product(standard_price=80.0)
        self._seed_internal_stock(product, 15.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }], shop_id=self.shop_location)
        self._confirm_so(so)

        picking = self._outgoing_pickings(so)[0]
        self.assertEqual(picking.location_id, self.shop_location)
        for move in picking.move_lines:
            self.assertEqual(move.location_id, self.shop_location)

    def test_confirm_stamps_cost_fields_on_lines(self):
        product = self._create_product(standard_price=100.0, other_cost=25.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 2.0,
        }])
        self._confirm_so(so)

        line = so.order_line
        self.assertAlmostEqual(line.cost_price, 100.0, places=2)
        self.assertAlmostEqual(line.other_cost_price, 25.0, places=2)
        self.assertAlmostEqual(line.cost_rate, 125.0, places=2)

    def test_confirm_reserves_quants_when_stock_available(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 8.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        picking = self._outgoing_pickings(self._confirm_so(so))[0]
        picking.action_assign()

        self.assertAlmostEqual(
            self._reserved_at_location(product), 5.0, places=2,
            msg='Expected quant reservation after assign')
