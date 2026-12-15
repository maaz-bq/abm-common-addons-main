# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleFullDelivery(SaleFlowCommon):
    """Full delivery: auto invoice, stock move, reserve clearance."""

    def test_full_delivery_creates_invoice_and_clears_reserve(self):
        product = self._create_product(standard_price=100.0, other_cost=20.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
            'price_unit': 150.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 10.0})

        invoice = self._invoice_for_picking(picking)
        self.assertTrue(invoice, 'Expected auto draft invoice on delivery validate')
        self.assertEqual(invoice.type, 'out_invoice')
        self.assertAlmostEqual(
            sum(invoice.invoice_line_ids.filtered(
                lambda l: l.product_id == product).mapped('quantity')),
            10.0,
        )
        self.assertAlmostEqual(so.order_line.qty_delivered, 10.0)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 0.0)
        self.assertAlmostEqual(self._qty_at_location(product), 0.0, places=2)

    def test_delivery_stamps_move_cost_from_product(self):
        product = self._create_product(standard_price=90.0, other_cost=15.0)
        self._seed_internal_stock(product, 5.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 5.0})

        move = picking.move_lines.filtered(lambda m: m.product_id == product)
        self.assertTrue(move)
        self.assertAlmostEqual(move.price_unit, 90.0, places=2)
        self.assertAlmostEqual(move.other_cost, 15.0, places=3)

    def test_full_delivery_creates_stock_valuation_layer(self):
        product = self._create_product(standard_price=100.0)
        self._seed_internal_stock(product, 4.0, unit_cost=100.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 4.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 4.0})

        svl = self.env['stock.valuation.layer'].search([
            ('product_id', '=', product.id),
            ('stock_move_id', 'in', picking.move_lines.ids),
        ])
        self.assertTrue(svl, 'Expected SVL on outgoing move')
        self.assertAlmostEqual(abs(svl.quantity), 4.0, places=2)

    def test_invoice_line_amounts_with_discount(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 2.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 2.0,
            'price_unit': 200.0,
            'discount': 10.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 2.0})

        invoice = self._invoice_for_picking(picking)
        line = invoice.invoice_line_ids.filtered(lambda l: l.product_id == product)
        self.assertTrue(line)
        self.assertAlmostEqual(line.price_unit, 200.0, places=2)
        self.assertAlmostEqual(line.discount, 10.0, places=2)
        self.assertAlmostEqual(line.quantity, 2.0, places=2)

    def test_multi_product_delivery_invoice_lines(self):
        p1 = self._create_product(standard_price=60.0)
        p2 = self._create_product(standard_price=40.0)
        self._seed_internal_stock(p1, 3.0)
        self._seed_internal_stock(p2, 2.0)

        so = self._create_sale_order([
            {'product_id': p1, 'product_uom_qty': 3.0, 'price_unit': 100.0},
            {'product_id': p2, 'product_uom_qty': 2.0, 'price_unit': 80.0},
        ])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {p1: 3.0, p2: 2.0})

        invoice = self._invoice_for_picking(picking)
        product_lines = invoice.invoice_line_ids.filtered('product_id')
        self.assertEqual(len(product_lines), 2)
