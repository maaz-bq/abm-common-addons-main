# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, models
from odoo.tools.float_utils import float_compare, float_is_zero


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    @api.depends('immediate_transfer', 'is_locked', 'state', 'move_lines.state', 'move_lines.product_uom_qty')
    def _compute_show_check_availability(self):
        """Keep Check Availability visible when moves still need reservation."""
        for picking in self:
            if picking.immediate_transfer or picking.state not in ('confirmed', 'waiting', 'assigned'):
                picking.show_check_availability = False
                continue
            picking.show_check_availability = any(
                move.state in ('waiting', 'confirmed', 'partially_available') and
                float_compare(move.product_uom_qty, 0, precision_rounding=move.product_uom.rounding) > 0
                for move in picking.move_lines
            )

    def action_assign(self):
        res = super(StockPicking, self).action_assign()

        quant_obj = self.env['stock.quant']
        for picking in self:
            if getattr(picking.picking_type_id, 'serial_assignment_mode', 'auto') == 'manual':
                continue
            source_location = picking.location_id
            for move in picking.move_lines.filtered(lambda m: m.state not in ('done', 'cancel')):
                rounding = move.product_id.uom_id.rounding
                tracked_lines = move.move_line_nosuggest_ids.filtered(
                    lambda l: l.product_id and l.product_id.tracking != 'none')
                used_lot_ids = set(tracked_lines.mapped('lot_id').ids)
                for line in tracked_lines:
                    lot_ok = False
                    if line.lot_id:
                        lot_quants = quant_obj.search([
                            ('product_id', '=', line.product_id.id),
                            ('lot_id', '=', line.lot_id.id),
                            ('location_id', '=', source_location.id),
                        ])
                        lot_ok = any(
                            float_compare(q.quantity - q.reserved_quantity, 0.0, precision_rounding=rounding) > 0
                            for q in lot_quants
                        )
                    if lot_ok:
                        continue

                    replacement_lot = False
                    candidate_quants = quant_obj.search([
                        ('product_id', '=', line.product_id.id),
                        ('location_id', '=', source_location.id),
                        ('lot_id', '!=', False),
                    ], order='in_date,id')
                    for quant in candidate_quants:
                        if quant.lot_id.id in used_lot_ids:
                            continue
                        if float_compare(quant.quantity - quant.reserved_quantity, 0.0, precision_rounding=rounding) > 0:
                            replacement_lot = quant.lot_id
                            break
                    if replacement_lot:
                        if line.lot_id:
                            used_lot_ids.discard(line.lot_id.id)
                        line.write({'lot_id': replacement_lot.id})
                        used_lot_ids.add(replacement_lot.id)
        return res
