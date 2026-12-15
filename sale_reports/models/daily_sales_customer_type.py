from odoo import fields, models


class DailySalesCustomerType(models.Model):
    """Lookup of `res.partner.mobile_customer_type` values for multi-select.

    The `code` matches `res.partner.mobile_customer_type` so we can drive a
    `mobile_customer_type IN (...)` SQL filter from the wizard selection.
    """

    _name = "daily.sales.customer.type"
    _description = "Daily Sales Report - Customer Type"
    _order = "sequence, id"

    code = fields.Char(string="Code", required=True, index=True)
    name = fields.Char(string="Name", required=True, translate=True)
    sequence = fields.Integer(default=10)

    _sql_constraints = [
        ("code_unique", "unique(code)", "Customer type code must be unique."),
    ]
