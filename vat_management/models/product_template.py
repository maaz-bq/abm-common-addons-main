# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    sd_price = fields.Float(
        string='Supplementary Duty (SD) Price',
        digits=(18, 4),
        copy=False,
    )


class ProductProduct(models.Model):
    _inherit = 'product.product'

    sd_price = fields.Float(
        related='product_tmpl_id.sd_price',
        string='Supplementary Duty (SD) Price',
        digits=(18, 4),
        readonly=False,
        store=True,
    )
