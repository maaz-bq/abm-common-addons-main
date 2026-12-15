# -*- coding: utf-8 -*-
from odoo import fields, models


class StockLocation(models.Model):
    _inherit = 'stock.location'

    flagship_store = fields.Boolean(
        string='Flagship Store',
        default=False,
        index=True,
        help='Set on flagship shop stock locations; use for filtering and reporting.',
    )