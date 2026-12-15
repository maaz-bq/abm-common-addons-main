# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSalePartialDelivery(SaleFlowCommon):
    """Partial delivery, backorder, and no-backorder paths."""

    def test_partial_delivery_with_backorder(self):
        product = self._create_product(standard_price=100.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
            'price_unit': 120.0,
        }])
        self._confirm_so(so)
        pick1 = self._outgoing_pickings(so)[0]
        self._validate_picking(pick1, {product: 4.0}, backorder='create')

        inv1 = self._invoice_for_picking(pick1)
        self.assertTrue(inv1)
        self.assertAlmostEqual(
            sum(inv1.invoice_line_ids.filtered(
                lambda l: l.product_id == product).mapped('quantity')),
            4.0,
        )
        self.assertAlmostEqual(so.order_line.qty_delivered, 4.0)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 6.0)

        pickings = self._outgoing_pickings(so)
        self.assertEqual(len(pickings), 2)
        pick2 = pickings.filtered(lambda p: p.state != 'done')
        self.assertTrue(pick2)
        self.assertAlmostEqual(
            pick2.move_lines.filtered(
                lambda m: m.product_id == product).product_uom_qty,
            6.0,
        )

    def test_second_partial_completes_delivery(self):
        product = self._create_product(standard_price=80.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
        }])
        self._confirm_so(so)
        pick1 = self._outgoing_pickings(so)[0]
        self._validate_picking(pick1, {product: 4.0}, backorder='create')

        pick2 = self._outgoing_pickings(so).filtered(lambda p: p.state != 'done')[0]
        self._validate_picking(pick2, {product: 6.0})

        self.assertAlmostEqual(so.order_line.qty_delivered, 10.0)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 0.0)
        self.assertAlmostEqual(self._qty_at_location(product), 0.0, places=2)

    def test_partial_no_backorder_clears_reserve(self):
        product = self._create_product(standard_price=70.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 4.0}, backorder='cancel')

        self.assertAlmostEqual(so.order_line.qty_delivered, 4.0)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 0.0)

        inv = self._invoice_for_picking(picking)
        self.assertTrue(inv)
        self.assertAlmostEqual(
            sum(inv.invoice_line_ids.filtered(
                lambda l: l.product_id == product).mapped('quantity')),
            4.0,
        )
