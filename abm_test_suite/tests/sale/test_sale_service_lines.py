# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleServiceLines(SaleFlowCommon):
    """Service-only and mixed storable + service orders."""

    def test_service_only_so_auto_invoices_on_confirm(self):
        service = self._create_service_product(list_price=75.0)

        so = self._create_sale_order([{
            'product_id': service,
            'product_uom_qty': 1.0,
            'price_unit': 75.0,
        }])
        self._confirm_so(so)

        self.assertFalse(so.picking_ids)
        self.assertTrue(so.invoice_ids)
        invoice = so.invoice_ids[0]
        self.assertEqual(invoice.type, 'out_invoice')
        self.assertTrue(so.is_service_invoice)

    def test_mixed_order_service_on_first_delivery_invoice(self):
        product = self._create_product(standard_price=60.0)
        service = self._create_service_product()
        self._seed_internal_stock(product, 5.0)

        so = self._create_sale_order([
            {'product_id': product, 'product_uom_qty': 5.0, 'price_unit': 100.0},
            {'product_id': service, 'product_uom_qty': 1.0, 'price_unit': 50.0},
        ])
        self._confirm_so(so)
        self.assertTrue(so.picking_ids)

        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 5.0})

        invoice = self._invoice_for_picking(picking)
        self.assertTrue(invoice)
        products = invoice.invoice_line_ids.mapped('product_id')
        self.assertIn(product, products)
        self.assertIn(service, products)
        self.assertTrue(so.is_service_invoice)

    def test_zero_qty_done_line_not_invoiced(self):
        p1 = self._create_product(standard_price=40.0)
        p2 = self._create_product(standard_price=30.0)
        self._seed_internal_stock(p1, 5.0)
        self._seed_internal_stock(p2, 5.0)

        so = self._create_sale_order([
            {'product_id': p1, 'product_uom_qty': 3.0, 'price_unit': 90.0},
            {'product_id': p2, 'product_uom_qty': 2.0, 'price_unit': 80.0},
        ])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {p1: 3.0, p2: 0.0})

        invoice = self._invoice_for_picking(picking)
        inv_products = invoice.invoice_line_ids.mapped('product_id')
        self.assertIn(p1, inv_products)
        self.assertNotIn(p2, inv_products)
