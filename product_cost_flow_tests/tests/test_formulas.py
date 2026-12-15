# -*- coding: utf-8 -*-
"""Pure formula checks for the cost engine (no DB stock moves required for math)."""
from __future__ import division

import unittest

from odoo.tests.common import tagged

from .common import ProductCostFlowCommon, round3


def weighted_avg_other_cost(old_rate, old_qty, added_total, added_qty):
    denom = old_qty + added_qty
    if denom <= 0:
        return old_rate
    return ((old_rate * old_qty) + added_total) / denom


def fg_cost_price_from_rm(rm_lines, fg_qty):
    if fg_qty <= 0:
        return 0.0
    rm_total = 0.0
    for rm in rm_lines:
        rm_total += (rm['standard_price'] + rm['other_cost']) * rm['qty']
    return round(rm_total / fg_qty, 2)


def avco_standard_price(old_std, old_qty, incoming_unit, incoming_qty):
    denom = old_qty + incoming_qty
    if denom <= 0:
        return incoming_unit
    return ((old_std * old_qty) + (incoming_unit * incoming_qty)) / denom


class TestCostFormulasStandalone(unittest.TestCase):
    """Runnable without Odoo registry: python3 -m unittest ..."""

    def test_receipt_dilution_incoming_zero(self):
        new_oc = weighted_avg_other_cost(47.640, 168409.55, 0.0, 3000.0)
        self.assertAlmostEqual(round3(new_oc), 46.806, places=3)

    def test_apply_on_diluted_pool(self):
        diluted = weighted_avg_other_cost(47.640, 168409.55, 0.0, 3000.0)
        qty_after = 171409.55
        latest = 3148978.05
        applied = (diluted * qty_after + latest) / qty_after
        self.assertAlmostEqual(round3(applied), round3(diluted + latest / qty_after), places=3)

    def test_apply_undiluted_quant_pool(self):
        # New quants at 0, old at 47.640
        pool = 47.640 * 168409.55
        qty_after = 171409.55
        latest = 3148978.05
        applied = (pool + latest) / qty_after
        expected = (47.640 * 168409.55 + latest) / qty_after
        self.assertAlmostEqual(applied, expected, places=6)

    def test_fg_cost_includes_rm_other_cost(self):
        self.assertEqual(
            fg_cost_price_from_rm(
                [{'standard_price': 100.0, 'other_cost': 20.0, 'qty': 5.0}],
                10.0),
            60.0)

    def test_avco(self):
        self.assertAlmostEqual(
            avco_standard_price(179.703, 168409.55, 177.200, 3000.0),
            179.659, places=3)

    def test_undiluted_overstates_inventory(self):
        old_oc = 47.640
        qty_before = 168409.55
        fg_qty = 3000.0
        diluted = weighted_avg_other_cost(old_oc, qty_before, 0.0, fg_qty)
        self.assertAlmostEqual(
            diluted * (qty_before + fg_qty),
            old_oc * qty_before,
            places=4)
        self.assertAlmostEqual(
            old_oc * (qty_before + fg_qty) - old_oc * qty_before,
            old_oc * fg_qty,
            places=4)


@tagged('post_install', '-at_install', 'product_cost_flow')
class TestCostFormulasOnPicking(ProductCostFlowCommon):
    """Assert helpers on stock.picking match the standalone formulas."""

    def test_weighted_avg_matches_engine(self):
        picking = self.env['stock.picking']
        self.assertAlmostEqual(
            round3(picking._weighted_avg_other_cost(47.640, 168409.55, 0.0, 3000.0)),
            46.806,
            places=3)

    def test_average_other_cost_mo_path_keeps_incoming_total(self):
        # Empty recordset → no purchase_id → incoming total is used (MO / conversion)
        picking = self.env['stock.picking']
        result = picking._average_other_cost(10.0, 100.0, 500.0, 100.0)
        self.assertAlmostEqual(result, 7.5, places=6)

    def test_average_other_cost_po_path_forces_zero_added(self):
        po = self._create_purchase_order(
            self._create_product(standard_price=10.0), 10, 10.0)
        # Use a picking linked to the PO (even draft) so purchase_id is set
        po.button_confirm()
        picking = po.picking_ids[:1]
        self.assertTrue(picking.purchase_id)
        # Even if a large incoming total is passed, PO gate forces 0
        result = picking._average_other_cost(47.640, 1000.0, 99999.0, 100.0)
        self.assertAlmostEqual(result, (47.640 * 1000.0) / 1100.0, places=6)
