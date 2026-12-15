from odoo import fields, models


class DivisionTracking(models.Model):
    _inherit = "division"

    name = fields.Char(tracking=True)
    country_id = fields.Many2one("res.country", tracking=True)

