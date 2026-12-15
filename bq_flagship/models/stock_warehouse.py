# -*- coding: utf-8 -*-
from odoo import fields, models


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    flagship_shop_id = fields.Many2one(
        'flagship.shop', string='Flagship Shop', ondelete='restrict', copy=False,
    )

    def _get_locations_values(self, vals, code=False):
        sub_locations = super(StockWarehouse, self)._get_locations_values(vals, code=code)
        if self.env.context.get('flagship_warehouse_names'):
            prefix = (vals.get('code') or code or '').strip()
            for loc_vals in sub_locations.values():
                loc_vals['name'] = '%s / %s' % (prefix, loc_vals['name'])
        return sub_locations