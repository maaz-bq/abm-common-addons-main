# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare, float_is_zero


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _is_manual_serial_scan_mode(self):
        self.ensure_one()
        picking_type = self.picking_type_id or self.picking_id.picking_type_id
        if not picking_type:
            return False
        return picking_type._is_manual_serial_scan_operation_type()

    def _use_custom_serial_reservation(self, location_id, lot_id):
        """Return False in manual scan mode so traceability auto-reserve is skipped."""
        if self._is_manual_serial_scan_mode():
            return False
        return super(StockMove, self)._use_custom_serial_reservation(location_id, lot_id)

    def _generate_serial_numbers(self, next_serial_count=False):
        self.ensure_one()
        if self._is_manual_serial_scan_mode():
            raise UserError(_(
                'Serial/lot assignment is set to Manual on this operation type. '
                'Scan each serial with the Barcode app instead of generating them here.'
            ))
        return super(StockMove, self)._generate_serial_numbers(next_serial_count)

    def _is_manual_skip_standard_assign_move(self):
        """Moves that must not auto-reserve serials (barcode scan assigns them)."""
        self.ensure_one()
        return (
            self._is_manual_serial_scan_mode()
            and self.product_id.tracking == 'serial'
        )

    def _manual_serial_moves_set_availability_state(self):
        """Hint move state from source availability without creating quant reservations."""
        for move in self:
            if move.state in ('done', 'cancel', 'draft'):
                continue
            available = self.env['stock.quant']._get_available_quantity(
                move.product_id, move.location_id)
            rounding = move.product_uom.rounding
            if float_compare(available, move.product_uom_qty, precision_rounding=rounding) >= 0:
                move.state = 'assigned'
            elif not float_is_zero(available, precision_rounding=rounding):
                move.state = 'partially_available'
            else:
                move.state = 'confirmed'

    def _manual_untracked_qty_to_fill(self):
        """Max qty_done for auto-fill that does not exceed quant reservations."""
        self.ensure_one()
        rounding = self.product_uom.rounding
        reserved = self.reserved_availability
        if float_is_zero(reserved, precision_rounding=rounding):
            return 0.0
        return min(self.product_uom_qty, reserved)

    def _action_assign(self):
        """PO/SO paths call moves._action_assign(), not always picking.action_assign()."""
        manual_scan_moves = self.filtered(lambda m: m._is_manual_skip_standard_assign_move())
        other_moves = self - manual_scan_moves
        res = super(StockMove, other_moves)._action_assign() if other_moves else True
        if manual_scan_moves:
            manual_scan_moves._manual_serial_moves_set_availability_state()
        pickings = self.mapped('picking_id').filtered(
            lambda p: p._is_manual_serial_scan_picking()
        )
        if pickings:
            pickings._prepare_manual_barcode_scan()
        incoming_serial_moves = self.filtered(
            lambda m: m.picking_type_id.code == 'incoming'
            and m.product_id.tracking == 'serial'
            and m.state not in ('done', 'cancel')
            and m.picking_id
        )
        for move in incoming_serial_moves:
            move.picking_id._remove_incoming_serial_bulk_qty_done_lines(move)
        return res
