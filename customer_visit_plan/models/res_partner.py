# Copyright 2025 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    customer_latitude = fields.Float(
        string='Customer Latitude',
        digits=(16, 7),
    )
    customer_longitude = fields.Float(
        string='Customer Longitude',
        digits=(16, 7),
    )
