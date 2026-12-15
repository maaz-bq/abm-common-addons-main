from odoo import models


class SaleDivision(models.Model):
    _name = "sale.division"
    _inherit = ["sale.division", "sales.zone.target.zone.mixin"]
