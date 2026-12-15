from odoo import fields, models


class SaleDivision(models.Model):
    _name = "sale.division"
    _inherit = ["sale.division", "sales.designation.zone.mixin"]

    _DESIGNATION_FIELD = "dsm_employee_id"
    _DESIGNATION_ROLE = "dsm"

    dsm_employee_id = fields.Many2one(
        "hr.employee",
        string="DSM",
        tracking=True,
        help="Divisional Sales Manager responsible for this sales division.",
    )
