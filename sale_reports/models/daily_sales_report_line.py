from odoo import fields, models


class DailySalesReportLine(models.TransientModel):
    """One row per Branch Location for the Daily Sales Report."""

    _name = "daily.sales.report.line"
    _description = "Daily Sales Report Line"
    _order = "shop_name asc, id asc"

    wizard_id = fields.Many2one(
        "daily.sales.report.wizard",
        string="Wizard",
        required=True,
        ondelete="cascade",
        index=True,
    )
    shop_id = fields.Many2one("stock.location", string="Branch Location")
    # Stored at create time so the tree view orders deterministically and the
    # value is readily available for PDF/Excel rendering without re-resolving
    # the Many2one.
    shop_name = fields.Char(string="Branch", index=True)
    customer_type_label = fields.Char(string="Customer Type")
    approved_order_amount = fields.Monetary(
        string="Approved Order Amount",
        currency_field="currency_id",
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id,
    )
