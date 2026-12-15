# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models
from odoo.tools.float_utils import float_compare


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    available_lot_ids = fields.Many2many(
        comodel_name='stock.production.lot',
        string='Available Lots/Serials',
        compute='_compute_available_lot_ids',
        help='Lots/serials with available quantity in the source location. '
             'Used to restrict lot selection to stock actually in the location.')

    def _include_on_hand_reserved_lots_for_selection(self):
        """Override in stock_barcode_manual_serial for manual barcode scan mode."""
        return False

    @api.depends('product_id', 'location_id', 'company_id', 'picking_id')
    def _compute_available_lot_ids(self):
        """Compute lots selectable for this move line.

        - Incoming/supplier/inventory/production: all lots for the product.
        - Internal/transit/customer: lots with free quantity in the source location,
          plus on-hand reserved lots when the selection hook allows it.
        """
        for line in self:
            if not line.product_id or not line.location_id:
                line.available_lot_ids = self.env['stock.production.lot']
                continue

            if line.product_id.tracking == 'none':
                line.available_lot_ids = self.env['stock.production.lot']
                continue

            usage = line.location_id.usage
            if usage in ('supplier', 'inventory', 'production'):
                lots = self.env['stock.production.lot'].search([
                    ('product_id', '=', line.product_id.id),
                    '|', ('company_id', '=', False), ('company_id', '=', line.company_id.id),
                ])
                line.available_lot_ids = lots
                continue

            if usage not in ('internal', 'transit', 'customer'):
                line.available_lot_ids = self.env['stock.production.lot'].search([
                    ('product_id', '=', line.product_id.id),
                    '|', ('company_id', '=', False), ('company_id', '=', line.company_id.id),
                ])
                continue

            reserved_here = line.move_id.move_line_ids.filtered(
                lambda l: l.product_id == line.product_id
            ).mapped('lot_id')
            reserved_lot_ids = set(reserved_here.ids)
            include_reserved = line._include_on_hand_reserved_lots_for_selection()

            rounding = line.product_id.uom_id.rounding
            quants = self.env['stock.quant'].search([
                ('product_id', '=', line.product_id.id),
                ('location_id', '=', line.location_id.id),
                ('lot_id', '!=', False),
            ])

            def _quant_lot_is_selectable(quant):
                available = quant.quantity - quant.reserved_quantity
                if float_compare(available, 0.0, precision_rounding=rounding) > 0:
                    return True
                if float_compare(quant.quantity, 0.0, precision_rounding=rounding) > 0:
                    return include_reserved or quant.lot_id.id in reserved_lot_ids
                return False

            available_lots = quants.filtered(_quant_lot_is_selectable).mapped('lot_id')
            if line.lot_id:
                available_lots |= line.lot_id
            line.available_lot_ids = available_lots
