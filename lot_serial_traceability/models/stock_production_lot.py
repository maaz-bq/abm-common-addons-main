# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class StockProductionLot(models.Model):
    _inherit = 'stock.production.lot'

    active = fields.Boolean(
        default=True,
        help='Uncheck to archive this lot/serial. Only allowed when it is not linked with stock and not used in assembly.')

    linked_with_stock = fields.Boolean(
        'Linked with Stock',
        default=True,
        help='True by default; set to False only when the serial/lot is generated from the pregenerate wizard.')

    used_in_assembly = fields.Boolean(
        string='Used in Assembly',
        default=False,
        help='True when this serial/lot is linked to an assembly (body, raw material, or finished good).')

    pending_mc_head_id = fields.Many2one(
        'single.line.mo2.head',
        string='Pending Material Conversion',
        ondelete='set null',
        index=True,
        copy=False,
        help='Set when a pre-generated label is assigned to a confirmed Material Conversion '
             'but not yet produced into stock.',
    )

    lot_state = fields.Selection(
        [
            ('available_for_use', 'Available for use'),
            ('assigned_mc', 'Assigned to Material Conversion'),
            ('in_stock', 'In stock'),
        ],
        string='Lot State',
        compute='_compute_lot_state',
        store=False,
        help='Available for use: no stock yet. In stock: has quantity on hand.')

    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        compute='_compute_location_id',
        store=True,
        index=True,
        help='Current internal/transit location when on hand in exactly one location.')

    _sql_constraints = [
        ('unique_serial_number', 'unique(name)', 
        'Each serial number must be unique across all products. Duplicate serial numbers are not allowed, even for different products.')
    ]

    @api.depends('quant_ids', 'quant_ids.quantity', 'quant_ids.location_id.usage', 'pending_mc_head_id')
    def _compute_lot_state(self):
        for lot in self:
            internal_quants = lot.quant_ids.filtered(
                lambda q: q.location_id.usage in ('internal', 'transit')
            )
            qty = sum(internal_quants.mapped('quantity'))
            if qty > 0:
                lot.lot_state = 'in_stock'
            elif lot.pending_mc_head_id:
                lot.lot_state = 'assigned_mc'
            else:
                lot.lot_state = 'available_for_use'

    @api.depends('quant_ids', 'quant_ids.location_id', 'quant_ids.quantity', 'quant_ids.location_id.usage')
    def _compute_location_id(self):
        for lot in self:
            quants = lot.quant_ids.filtered(
                lambda q: q.location_id.usage in ('internal', 'transit') and q.quantity > 0
            )
            locations = quants.mapped('location_id')
            lot.location_id = locations[0] if len(locations) == 1 else False

    def write(self, vals):
        if vals.get('active') is False:
            for lot in self:
                linked = vals.get('linked_with_stock', lot.linked_with_stock)
                used = vals.get('used_in_assembly', lot.used_in_assembly)
                if linked or used:
                    raise UserError(_(
                        'You can only archive a lot/serial when "Linked with Stock" and '
                        '"Used in Assembly" are both unchecked. (%s)'
                    ) % lot.display_name)
        return super().write(vals)

    def abm_truncate_zpl_label_text(self, text, max_length):
        """Shorten human-readable lines for small physical labels (lot name is never truncated)."""
        if not text:
            return ''
        s = str(text).strip()
        if max_length and len(s) > max_length:
            return s[:max_length]
        return s
