from odoo import fields, models


class SaleCluster(models.Model):
    _name = "sale.cluster"
    _inherit = ["sale.cluster", "sales.designation.zone.mixin"]

    _DESIGNATION_FIELD = "agm_employee_id"
    _DESIGNATION_ROLE = "agm"

    agm_employee_id = fields.Many2one(
        "hr.employee",
        string="AGM",
        tracking=True,
        help="Assistant General Manager responsible for this cluster.",
    )
