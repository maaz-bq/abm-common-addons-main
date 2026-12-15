from odoo import fields, models


class ResCountry(models.Model):
    _name = "res.country"
    _inherit = ["res.country", "sales.designation.zone.mixin"]

    _DESIGNATION_FIELD = "gm_employee_id"
    _DESIGNATION_ROLE = "gm"

    gm_employee_id = fields.Many2one(
        "hr.employee",
        string="GM",
        help="General Manager assigned to this country (national level).",
    )
