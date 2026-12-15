from odoo import models


class SaleCluster(models.Model):
    _name = "sale.cluster"
    _inherit = ["sale.cluster", "sales.zone.target.zone.mixin"]
