# -*- coding: utf-8 -*-
# When product tracking is changed, sync track_in_assembly on conversion standard RM lines.

from odoo import fields, models


class ProductProduct(models.Model):
    _inherit = 'product.product'

    is_assembly = fields.Boolean(
        related='product_tmpl_id.is_assembly',
        readonly=False,
        store=True)

    def write(self, vals):
        res = super(ProductProduct, self).write(vals)
        if 'tracking' in vals:
            self.env['single.line.mo2.std.head']._sync_track_in_assembly_for_products(self.ids)
        return res
