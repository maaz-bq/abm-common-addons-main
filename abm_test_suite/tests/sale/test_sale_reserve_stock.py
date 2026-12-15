# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleReserveStock(SaleFlowCommon):
    """Custom order_reserve_stock and act_available_stock behaviour."""

    def test_unreserve_clears_order_reserve_stock(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        self._confirm_so(so)
        self.assertTrue(so.is_reserved_stock)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 5.0)

        so.action_unreserve_stock()
        self.assertFalse(so.is_reserved_stock)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 0.0)

    def test_manual_reserve_after_unreserve(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 4.0,
        }])
        self._confirm_so(so)
        so.action_unreserve_stock()
        self._refresh_availability(so)
        so.action_reserve_stock()

        self.assertTrue(so.is_reserved_stock)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 4.0)

    def test_second_so_reduces_act_available_stock(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 10.0)

        so1 = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 8.0,
        }])
        self._confirm_so(so1)

        so2 = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        line = so2.order_line
        line.check_availability()
        self.assertAlmostEqual(line.available_stock, 10.0, places=2)
        self.assertAlmostEqual(line.act_available_stock, 2.0, places=2)

    def test_reserve_fails_when_insufficient_act_available(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 10.0)

        so1 = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 8.0,
        }])
        self._confirm_so(so1)
        so1.action_unreserve_stock()
        self._refresh_availability(so1)

        so2 = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        self._confirm_so(so2)
        so2.action_unreserve_stock()
        self._refresh_availability(so2)

        # Re-reserve so1 (8) leaving only 2 free; so2 wants 5
        so1.action_reserve_stock()
        self._refresh_availability(so2)
        with self.assertRaises(ValidationError):
            so2.action_reserve_stock()

    def test_cancel_so_clears_reserve(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 3.0,
        }])
        self._confirm_so(so)
        self._cancel_so(so)

        self.assertFalse(so.is_reserved_stock)
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 0.0)

    def test_partial_delivery_reduces_order_reserve_stock(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 10.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 4.0}, backorder='create')

        self.assertAlmostEqual(so.order_line.order_reserve_stock, 6.0)
