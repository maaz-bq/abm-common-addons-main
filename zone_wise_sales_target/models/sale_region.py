from odoo import models


class SaleRegion(models.Model):
    _name = "sale.region"
    _inherit = ["sale.region", "sales.zone.target.zone.mixin"]
