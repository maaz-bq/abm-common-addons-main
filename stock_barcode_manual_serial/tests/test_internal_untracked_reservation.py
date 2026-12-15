# -*- coding: utf-8 -*-
"""Regression tests for WH/INT/07827 class reservation desync on manual internal transfers."""
from odoo.tests import tagged

from .common import ManualSerialBarcodeCommon


@tagged('post_install', '-at_install')
class TestInternalUntrackedReservation(ManualSerialBarcodeCommon):
    """Mixed serial + non-tracked internal transfers must keep quants in sync."""

    def _setup_wh_int_07827_scenario(self, on_hand=6.0, untracked_demand=18.0):
        """Mirror WH/INT/07827: partial stock, mixed serial + non-tracked internal."""
        untracked = self._create_untracked_product()
        serial = self._create_serial_product()
        lot = self._add_serial_stock(serial, self.stock_loc)
        self.Quant._update_available_quantity(untracked, self.stock_loc, on_hand)

        picking = self._create_internal_picking([
            (serial, 1),
            (untracked, untracked_demand),
        ])
        picking.action_assign()

        serial_line = self._first_serial_line(picking)
        serial_line.write({'lot_id': lot.id, 'qty_done': 1})

        untracked_move = picking.move_lines.filtered(
            lambda m: m.product_id == untracked)
        self.assertAlmostEqual(
            untracked_move.reserved_availability, on_hand, places=2,
            msg='Expected partial reservation matching on-hand stock',
        )
        return picking, untracked, serial, on_hand

    def test_untracked_auto_fill_capped_at_reserved_qty(self):
        """qty_done must not exceed reserved qty (WH/INT/07827 root cause)."""
        picking, untracked, _serial, on_hand = self._setup_wh_int_07827_scenario()

        picking._apply_manual_untracked_zero_done_quantities()

        untracked_lines = picking.move_line_ids.filtered(
            lambda ml: ml.product_id == untracked)
        total_done = sum(untracked_lines.mapped('qty_done'))
        self.assertAlmostEqual(total_done, on_hand, places=2)
        self.assertLess(total_done, 18.0)
        for ml in untracked_lines:
            self.assertLessEqual(ml.qty_done, ml.product_qty)
        self._assert_reservation_in_sync(untracked, self.stock_loc)

    def test_cancel_after_untracked_auto_fill(self):
        """Cancel/unreserve must work when reservations were kept in sync."""
        picking, untracked, _serial, _on_hand = self._setup_wh_int_07827_scenario()

        picking._apply_manual_untracked_zero_done_quantities()
        self._assert_reservation_in_sync(untracked, self.stock_loc)

        # custom_stock may require a cancel note on pickings; set if the field exists.
        if 'note' in picking._fields:
            picking.note = 'test reservation sync cancel'
        picking.action_cancel()
        self.assertEqual(picking.state, 'cancel')
        self._assert_reservation_in_sync(untracked, self.stock_loc)

    def test_prepare_scan_recomputes_non_tracked_state(self):
        """Non-tracked moves use reserved_availability, not source availability."""
        picking, untracked, _serial, on_hand = self._setup_wh_int_07827_scenario()

        untracked_move = picking.move_lines.filtered(
            lambda m: m.product_id == untracked)
        picking._prepare_manual_barcode_scan()

        self.assertEqual(untracked_move.state, 'partially_available')
        self.assertAlmostEqual(untracked_move.reserved_availability, on_hand, places=2)

    def test_untracked_wizard_apply_respects_reservation(self):
        """Wizard path for mixed pickings must not over-fill non-tracked qty_done."""
        picking, untracked, _serial, on_hand = self._setup_wh_int_07827_scenario()

        wiz = self.env['stock.manual.untracked.transfer'].create({
            'pick_ids': [(4, picking.id)],
        })
        wiz.process()

        untracked_lines = picking.move_line_ids.filtered(
            lambda ml: ml.product_id == untracked)
        total_done = sum(untracked_lines.mapped('qty_done'))
        self.assertLessEqual(total_done, on_hand)
        self._assert_reservation_in_sync(untracked, self.stock_loc)
