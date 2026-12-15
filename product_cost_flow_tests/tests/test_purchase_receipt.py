# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import ProductCostFlowCommon, round3


@tagged('post_install', '-at_install', 'product_cost_flow')
class TestPurchaseReceipt(ProductCostFlowCommon):
    """Full purchase receipt dilutes other_cost; AVCO updates standard_price."""

    def test_receipt_dilutes_existing_other_cost_incoming_at_zero(self):
        product = self._create_product(standard_price=100.0, other_cost=40.0)
        qty_before = 100.0
        self._seed_internal_stock(product, qty_before, unit_cost=100.0, other_cost=40.0)

        receive_qty = 50.0
        po_price = 120.0
        po = self._create_purchase_order(product, receive_qty, po_price)
        self._confirm_and_receive(po)

        expected_oc = self._expected_diluted_other_cost(40.0, qty_before, receive_qty)
        self._assert_product_other_cost(product, expected_oc)

        # Money in other-cost pool preserved within 3dp rate rounding noise
        self.assertAlmostEqual(
            self._other_cost_pool(product),
            40.0 * qty_before,
            delta=0.1)

        product.invalidate_cache()
        expected_std = ((100.0 * qty_before) + (po_price * receive_qty)) / (qty_before + receive_qty)
        self.assertAlmostEqual(product.standard_price, expected_std, places=2)

        self.assertAlmostEqual(self._internal_qty(product), qty_before + receive_qty, places=2)

    def test_receipt_with_zero_prior_other_cost_stays_zero(self):
        product = self._create_product(standard_price=50.0, other_cost=0.0)
        po = self._create_purchase_order(product, 20.0, 55.0)
        self._confirm_and_receive(po)
        self._assert_product_other_cost(product, 0.0)
        self.assertAlmostEqual(product.standard_price, 55.0, places=2)

    def test_receipt_move_other_cost_matches_diluted_product(self):
        product = self._create_product(standard_price=80.0, other_cost=20.0)
        self._seed_internal_stock(product, 80.0, unit_cost=80.0, other_cost=20.0)
        po = self._create_purchase_order(product, 20.0, 90.0)
        picking = self._confirm_and_receive(po)
        expected_oc = self._expected_diluted_other_cost(20.0, 80.0, 20.0)
        move = picking.move_lines.filtered(lambda m: m.product_id == product)
        self.assertTrue(move)
        self.assertAlmostEqual(move.other_cost, expected_oc, places=3)
