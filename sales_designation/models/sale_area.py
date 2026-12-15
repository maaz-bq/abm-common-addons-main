from odoo import fields, models


class SaleArea(models.Model):
    _name = "sale.area"
    _inherit = ["sale.area", "sales.designation.zone.mixin"]

    _DESIGNATION_FIELD = "asm_employee_id"
    _DESIGNATION_ROLE = "asm"

    asm_employee_id = fields.Many2one(
        "hr.employee",
        string="ASM",
        tracking=True,
        help="Area Sales Manager responsible for this sales area.",
    )
