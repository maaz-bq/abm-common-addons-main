# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import ProductCostFlowCommon, round3


@tagged('post_install', '-at_install', 'product_cost_flow')
class TestOtherCostApply(ProductCostFlowCommon):
    """Apply Cost adds latest_other_cost onto the quant pool after receipt dilution."""

    def test_apply_after_receipt_uses_quant_pool_plus_latest(self):
        product = self._create_product(standard_price=100.0, other_cost=40.0)
        qty_before = 100.0
        self._seed_internal_stock(product, qty_before, unit_cost=100.0, other_cost=40.0)

        receive_qty = 50.0
        po = self._create_purchase_order(product, receive_qty, 120.0)
        self._confirm_and_receive(po)

        diluted = self._expected_diluted_other_cost(40.0, qty_before, receive_qty)
        self._assert_product_other_cost(product, diluted)

        latest = 3000.0
        self._prepare_other_cost_apply(po, latest)
        po.action_cost_apply()

        qty_after = qty_before + receive_qty
        expected = round3((diluted * qty_after + latest) / qty_after)
        self._assert_product_other_cost(product, expected)
        self.assertTrue(po.is_other_cost_apply)

        # Move unit other_cost stamped from PO line total / demand qty
        move = po.picking_ids.filtered(lambda p: p.state == 'done').mapped('move_lines')[:1]
        self.assertTrue(move)
        self.assertAlmostEqual(
            move.other_cost,
            latest / receive_qty,
            places=3)

    def test_apply_preserves_standard_price(self):
        product = self._create_product(standard_price=80.0, other_cost=10.0)
        self._seed_internal_stock(product, 50.0, unit_cost=80.0, other_cost=10.0)
        po = self._create_purchase_order(product, 10.0, 90.0)
        self._confirm_and_receive(po)
        std_after_receipt = product.standard_price

        self._prepare_other_cost_apply(po, 500.0)
        po.action_cost_apply()
        product.invalidate_cache()
        self.assertAlmostEqual(product.standard_price, std_after_receipt, places=4)
