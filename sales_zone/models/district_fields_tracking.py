from odoo import fields, models


class DistrictTracking(models.Model):
    _inherit = "district"

    name = fields.Char(tracking=True)
    division_id = fields.Many2one("division", tracking=True)
    country_id = fields.Many2one("res.country", tracking=True)

