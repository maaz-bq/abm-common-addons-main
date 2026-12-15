# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    show_assign_mass_serial = fields.Boolean(
        'Show Assign Mass Serial Button',
        compute='_compute_show_assign_mass_serial',
        help='Technical field to show/hide the Assign Mass Serial button'
    )

    hide_produce_button = fields.Boolean(
        'Hide Produce Button',
        compute='_compute_hide_produce_button',
        help='Technical field to hide the Produce button when BOM has serial-tracked products/by-products'
    )

    @api.depends('product_id', 'product_id.tracking')
    def _compute_show_assign_mass_serial(self):
        for production in self:
            production.show_assign_mass_serial = (
                production.product_id and 
                production.product_id.tracking == 'serial'
            )

    @api.depends('bom_id', 'bom_id.bom_line_ids', 'bom_id.bom_line_ids.product_id', 
                 'bom_id.bom_line_ids.product_id.tracking',
                 'bom_id.byproduct_ids', 'bom_id.byproduct_ids.product_id',
                 'bom_id.byproduct_ids.product_id.tracking')
    def _compute_hide_produce_button(self):
        for production in self:
            hide = False
            if production.bom_id:
                # Check if any component has serial tracking
                component_has_serial = any(
                    line.product_id.tracking == 'serial' 
                    for line in production.bom_id.bom_line_ids 
                    if line.product_id
                )
                # Check if any by-product has serial tracking
                byproduct_has_serial = any(
                    byproduct.product_id.tracking == 'serial'
                    for byproduct in production.bom_id.byproduct_ids
                    if byproduct.product_id
                )
                hide = component_has_serial or byproduct_has_serial
            production.hide_produce_button = hide

    def action_assign_mass_serial(self):
        """Open wizard for mass serial number assignment"""
        self.ensure_one()
        if not self.product_id.tracking == 'serial':
            raise UserError(_('This product is not tracked by serial numbers.'))
        if self.state not in ('confirmed', 'planned', 'progress', 'to_close'):
            raise UserError(_('Serial numbers can only be assigned to confirmed or in-progress production orders.'))
        
        # Get finished move
        finished_move = self.move_finished_ids.filtered(
            lambda m: m.product_id == self.product_id and m.state != 'cancel'
        )
        if not finished_move:
            raise UserError(_('No finished product move found for this production order.'))
        
        finished_move = finished_move[0]
        qty_to_produce = int(finished_move.product_uom_qty)
        
        # Count existing move lines with serial numbers
        existing_lines = finished_move.move_line_ids.filtered(lambda ml: ml.lot_name)
        existing_count = len(existing_lines)
        remaining_count = qty_to_produce - existing_count
        
        action = {
            'name': _('Assign Mass Serial Numbers'),
            'type': 'ir.actions.act_window',
            'res_model': 'bquick.mass.serial.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_production_id': self.id,
                'default_product_id': self.product_id.id,
                'default_move_id': finished_move.id,
                'default_qty_to_produce': qty_to_produce,
                'default_existing_count': existing_count,
                'default_remaining_count': remaining_count,
            },
        }
        return action