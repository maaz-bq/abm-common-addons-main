# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleReturn(SaleFlowCommon):
    """Sale returns: credit note, qty_delivered, stock restore."""

    def _deliver_and_invoice(self, product, qty, price_unit=150.0):
        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': qty,
            'price_unit': price_unit,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: qty})
        return so, picking

    def test_full_return_creates_credit_note_and_restores_stock(self):
        product = self._create_product(standard_price=100.0, other_cost=10.0)
        self._seed_internal_stock(product, 10.0)

        so, picking = self._deliver_and_invoice(product, 10.0)
        self.assertAlmostEqual(self._qty_at_location(product), 0.0, places=2)

        return_pick = self._return_picking(picking, {product: 10.0})
        self._validate_picking(return_pick, {product: 10.0})

        credit = self._invoice_for_picking(return_pick, move_type='out_refund')
        self.assertTrue(credit, 'Expected auto credit note on return validate')
        self.assertAlmostEqual(
            sum(credit.invoice_line_ids.filtered(
                lambda l: l.product_id == product).mapped('quantity')),
            10.0,
        )
        self.assertAlmostEqual(so.order_line.qty_delivered, 0.0, places=2)
        self.assertAlmostEqual(self._qty_at_location(product), 10.0, places=2)

    def test_partial_return(self):
        product = self._create_product(standard_price=80.0)
        self._seed_internal_stock(product, 10.0)

        so, picking = self._deliver_and_invoice(product, 10.0)
        return_pick = self._return_picking(picking, {product: 3.0})
        self._validate_picking(return_pick, {product: 3.0})

        credit = self._invoice_for_picking(return_pick, move_type='out_refund')
        self.assertTrue(credit)
        self.assertAlmostEqual(
            sum(credit.invoice_line_ids.filtered(
                lambda l: l.product_id == product).mapped('quantity')),
            3.0,
        )
        self.assertAlmostEqual(so.order_line.qty_delivered, 7.0, places=2)
        self.assertAlmostEqual(self._qty_at_location(product), 3.0, places=2)
