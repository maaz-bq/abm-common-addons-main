# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class MrpBomLine(models.Model):
    _inherit = 'mrp.bom.line'

    requires_serial_lot = fields.Boolean(
        'Requires Serial/Lot',
        default=True,
        help='This component must be scanned or entered during assembly (for products with tracking).')

    @api.onchange('product_id')
    def _onchange_product_requires_serial_lot(self):
        if self.product_id:
            self.requires_serial_lot = self.product_id.tracking in ('lot', 'serial')
