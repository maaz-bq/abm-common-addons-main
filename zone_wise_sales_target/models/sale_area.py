from odoo import models


class SaleArea(models.Model):
    _name = "sale.area"
    _inherit = ["sale.area", "sales.zone.target.zone.mixin"]
