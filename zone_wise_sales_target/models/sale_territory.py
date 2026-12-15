from odoo import models


class SaleTerritory(models.Model):
    _name = "sale.territory"
    _inherit = ["sale.territory", "sales.zone.target.zone.mixin"]
