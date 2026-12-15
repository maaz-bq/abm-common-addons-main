# -*- coding: utf-8 -*-
from odoo import fields, models


class StockLocation(models.Model):
    _inherit = 'stock.location'

    # Live company ERPs already have this column from custom_stock (Location No).
    # Declaring it here lets sync and its tests match on it without that module.
    store_no = fields.Char(string='Location No', size=50, copy=False)
