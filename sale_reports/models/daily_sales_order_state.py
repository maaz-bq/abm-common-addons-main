from odoo import fields, models


class DailySalesOrderState(models.Model):
    """Lookup of `sale.order.state` values for multi-select.

    The `code` matches `sale.order.state` (including the `approve1` state
    contributed by `sale_multilevel_approval`).
    """

    _name = "daily.sales.order.state"
    _description = "Daily Sales Report - Sale Order State"
    _order = "sequence, id"

    code = fields.Char(string="Code", required=True, index=True)
    name = fields.Char(string="Name", required=True, translate=True)
    sequence = fields.Integer(default=10)
    is_default = fields.Boolean(
        string="Default",
        help="Pre-selected on the wizard when no state filter has been chosen.",
    )

    _sql_constraints = [
        ("code_unique", "unique(code)", "Sale order state code must be unique."),
    ]
