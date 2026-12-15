# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import ProductCostFlowCommon


@tagged('post_install', '-at_install', 'product_cost_flow')
class TestPartialPurchaseReceipt(ProductCostFlowCommon):
    """Partial then remaining receipt each dilute with incoming other-cost 0."""

    def test_two_step_receipt_dilutes_stepwise(self):
        product = self._create_product(standard_price=100.0, other_cost=50.0)
        self._seed_internal_stock(product, 100.0, unit_cost=100.0, other_cost=50.0)

        po = self._create_purchase_order(product, 40.0, 110.0)

        # First partial: 15 of 40
        self._confirm_and_receive(po, qty_done=15.0)
        oc_after_first = self._expected_diluted_other_cost(50.0, 100.0, 15.0)
        self._assert_product_other_cost(product, oc_after_first)
        self.assertAlmostEqual(self._internal_qty(product), 115.0, places=2)

        # Remaining backorder
        backorder = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        self.assertTrue(backorder, 'Expected a backorder picking for remaining qty')
        picking2 = backorder[0]
        picking2.action_assign()
        for move in picking2.move_lines:
            if move.move_line_ids:
                first = move.move_line_ids[0]
                first.qty_done = move.product_uom_qty
                (move.move_line_ids - first).write({'qty_done': 0.0})
            else:
                ml = self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'picking_id': picking2.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id,
                    'product_uom_qty': move.product_uom_qty,
                })
                ml.qty_done = move.product_uom_qty
        res = picking2.with_context(skip_manual_untracked_fill=True).button_validate()
        while isinstance(res, dict) and res.get('res_model'):
            model = res['res_model']
            wiz = self.env[model].browse(res['res_id'])
            if model in (
                'stock.immediate.transfer',
                'stock.backorder.confirmation',
                'stock.manual.untracked.transfer',
            ):
                res = wiz.process()
            else:
                break

        qty_before_second = 115.0
        qty_in_second = 25.0
        oc_after_second = self._expected_diluted_other_cost(
            oc_after_first, qty_before_second, qty_in_second)
        self._assert_product_other_cost(product, oc_after_second)
        self.assertAlmostEqual(self._internal_qty(product), 140.0, places=2)

        # Pool still equals original other-cost money (no Apply yet); allow 3dp rounding
        self.assertAlmostEqual(self._other_cost_pool(product), 50.0 * 100.0, delta=0.1)
