# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, models, _
from odoo.exceptions import UserError

# Dependency order for scoped test sends (masters before sale).
SCOPED_SEND_STEPS = (
    ('unit', 'uom.uom'),
    ('customer', 'res.partner'),
    ('product', 'product.product'),
    ('sale', 'stock.move.line'),
)


class VatSyncScope(models.AbstractModel):
    _name = 'vat.sync.scope'
    _description = 'VAT scoped dependency closure (test sends from deliveries)'

    @api.model
    def _eligible_pickings(self, pickings):
        return pickings.filtered(
            lambda picking: (
                picking.picking_type_id.code == 'outgoing'
                and picking.state == 'done'
                and picking.vat_api_eligible
            )
        )

    @api.model
    def closure_from_pickings(self, pickings):
        """Return related record ids for a scoped VAT test send."""
        pickings = self._eligible_pickings(pickings)
        if not pickings:
            raise UserError(_(
                'Select at least one done outgoing delivery marked VAT API Eligible.'
            ))
        move_lines = pickings._vat_sale_move_lines()
        if not move_lines:
            raise UserError(_(
                'No delivery move lines with qty done found on the selected pickings.'
            ))
        products = move_lines.mapped('product_id')
        partners = move_lines.mapped('picking_id.partner_id').mapped('commercial_partner_id')
        uoms = products.mapped('uom_id')
        return {
            'picking_ids': pickings.ids,
            'stock.move.line': move_lines.ids,
            'product.product': products.ids,
            'res.partner': partners.ids,
            'uom.uom': uoms.ids,
        }

    @api.model
    def summarize_closure(self, closure):
        return {
            'unit_count': len(closure.get('uom.uom', [])),
            'customer_count': len(closure.get('res.partner', [])),
            'product_count': len(closure.get('product.product', [])),
            'sale_line_count': len(closure.get('stock.move.line', [])),
        }
