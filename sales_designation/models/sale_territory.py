from odoo import fields, models


class SaleTerritory(models.Model):
    _name = "sale.territory"
    _inherit = ["sale.territory", "sales.designation.zone.mixin"]

    _DESIGNATION_FIELD = "so_employee_id"
    _DESIGNATION_ROLE = "so"

    so_employee_id = fields.Many2one(
        "hr.employee",
        string="Sales Officer (SO)",
        tracking=True,
        help="Sales Officer assigned to this sales territory.",
    )
