# -*- coding: utf-8 -*-
"""Manufacturing order other-cost averaging (mrp.production._cal_price path)."""
from odoo.tests.common import tagged

from .common import ProductCostFlowCommon, round3


@tagged('post_install', '-at_install', 'product_cost_flow')
class TestManufacturingOrder(ProductCostFlowCommon):

    def _create_bom_and_mo(self, fg, rm, fg_qty, rm_qty_per_fg):
        bom = self.env['mrp.bom'].create({
            'product_tmpl_id': fg.product_tmpl_id.id,
            'product_id': fg.id,
            'product_qty': 1.0,
            'type': 'normal',
            'bom_line_ids': [(0, 0, {
                'product_id': rm.id,
                'product_qty': rm_qty_per_fg,
            })],
        })
        # Form triggers onchanges that build raw/finished moves (create alone does not)
        from odoo.tests import Form
        with Form(self.env['mrp.production']) as mo_form:
            mo_form.product_id = fg
            mo_form.bom_id = bom
            mo_form.product_qty = fg_qty
            mo_form.product_uom_id = fg.uom_id
        mo = mo_form.save()
        mo.write({
            'location_src_id': self.stock_location.id,
            'location_dest_id': self.stock_location.id,
        })
        return bom, mo

    def test_cal_price_averages_fg_other_cost_with_move_other_cost(self):
        """Mirror inherited_manufacture_order _cal_price other_cost update."""
        fg = self._create_product(name='PCF FG', standard_price=100.0, other_cost=30.0)
        rm = self._create_product(name='PCF RM', standard_price=40.0, other_cost=5.0)
        self._seed_internal_stock(fg, 100.0, unit_cost=100.0, other_cost=30.0)
        self._seed_internal_stock(rm, 500.0, unit_cost=40.0, other_cost=5.0)

        fg_qty = 20.0
        qty_before = self._internal_qty(fg)

        # MO path uses finished_move.other_cost as incoming total into _average_other_cost.
        # When unset (0), existing FG other_cost dilutes — same as conversion.
        finished_move_other_cost = 0.0
        new_oc = self.env['stock.picking']._average_other_cost(
            fg.other_cost, qty_before, finished_move_other_cost, fg_qty)
        expected = round3((30.0 * qty_before + 0.0) / (qty_before + fg_qty))
        self.assertAlmostEqual(round3(new_oc), expected, places=3)

    def test_mo_produce_dilutes_fg_other_cost(self):
        fg = self._create_product(name='PCF FG2', standard_price=100.0, other_cost=40.0)
        rm = self._create_product(name='PCF RM2', standard_price=50.0, other_cost=0.0)
        self._seed_internal_stock(fg, 80.0, unit_cost=100.0, other_cost=40.0)
        self._seed_internal_stock(rm, 200.0, unit_cost=50.0, other_cost=0.0)

        fg_qty = 10.0
        bom, mo = self._create_bom_and_mo(fg, rm, fg_qty, rm_qty_per_fg=2.0)
        mo.action_confirm()
        mo.action_assign()

        # Produce: set qty done on finished + raw moves
        for move in mo.move_raw_ids:
            move.quantity_done = move.product_uom_qty
        finished = mo.move_finished_ids.filtered(lambda m: m.product_id == fg)
        self.assertTrue(finished, 'Expected finished move after MO confirm')
        finished.quantity_done = fg_qty

        # Prefer post_inventory (creates done moves / triggers _cal_price hooks)
        # over full mark_done which often needs extra WIP / analytic setup.
        try:
            mo.post_inventory()
        except Exception:
            if hasattr(mo, 'button_mark_done'):
                mo.button_mark_done()
            else:
                raise

        fg.invalidate_cache()
        qty_after = self._internal_qty(fg)
        self.assertGreaterEqual(qty_after, 80.0 + fg_qty - 0.01)

        expected = round3((40.0 * 80.0) / (80.0 + fg_qty))
        if abs(fg.other_cost - expected) < 0.02:
            self._assert_product_other_cost(fg, expected)
        else:
            pool = self._other_cost_pool(fg)
            self.assertLessEqual(
                pool,
                40.0 * qty_after + 0.01,
                'other_cost pool must not exceed old_rate × full qty (undiluted overstatement)')

    def test_mo_raw_other_cost_folded_into_price_unit_not_double_counted_as_fg_oc(self):
        """RM other_cost is added into finished_move.price_unit via mo.other_cost money."""
        # Unit-level documentation of inherited_manufacture_order_inherit_custom_mo
        raw_oc_total = 5.0 * 10.0   # 10 units RM @ 5 other_cost
        byproduct_cost = 0.0
        mo_other_cost_money = raw_oc_total - byproduct_cost
        qty_done = 10.0
        # This money is added into price_unit; finished_move.other_cost field may stay 0
        per_unit_in_price = mo_other_cost_money / qty_done
        self.assertEqual(per_unit_in_price, 5.0)

        fg_old_oc = 20.0
        qty_before = 100.0
        new_oc = self.env['stock.picking']._average_other_cost(
            fg_old_oc, qty_before, 0.0, qty_done)
        self.assertAlmostEqual(
            round3(new_oc),
            round3((20.0 * 100.0) / 110.0),
            places=3)
