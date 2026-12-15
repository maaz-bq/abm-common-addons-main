from odoo import fields, models


class DistrictThanaTracking(models.Model):
    _inherit = "district.thana"

    name = fields.Char(tracking=True)
    district_id = fields.Many2one("district", tracking=True)
    division_id = fields.Many2one("division", tracking=True)
    country_id = fields.Many2one("res.country", tracking=True)
    sale_territory_id = fields.Many2one("sale.territory", tracking=True)

