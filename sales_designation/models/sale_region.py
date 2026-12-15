from odoo import fields, models


class SaleRegion(models.Model):
    _name = "sale.region"
    _inherit = ["sale.region", "sales.designation.zone.mixin"]

    _DESIGNATION_FIELD = "rsm_employee_id"
    _DESIGNATION_ROLE = "rsm"

    rsm_employee_id = fields.Many2one(
        "hr.employee",
        string="RSM",
        tracking=True,
        help="Regional Sales Manager responsible for this sales region.",
    )
