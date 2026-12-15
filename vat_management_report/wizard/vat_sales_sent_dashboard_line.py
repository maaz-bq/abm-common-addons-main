# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models


class VatSalesSentDashboardLine(models.TransientModel):
    _name = 'vat.sales.sent.dashboard.line'
    _description = 'VAT sales sent monthly dashboard row'
    _order = 'month_start, id'

    wizard_id = fields.Many2one(
        'vat.sales.sent.report.wizard',
        string='Wizard',
        required=True,
        ondelete='cascade',
    )
    month_start = fields.Date(string='Month', required=True)
    month_label = fields.Char(string='Month label', required=True)
    daily_cap_percent = fields.Float(string='Daily cap %', digits=(16, 2))
    monthly_cap_percent = fields.Float(string='Monthly cap %', digits=(16, 2))
    fg_delivery_count = fields.Integer(
        string='FG deliveries',
        help='Done outgoing FG deliveries in the month (cap pool).',
    )
    sent_delivery_count = fields.Integer(string='Sent deliveries')
    eligible_delivery_count = fields.Integer(string='Eligible deliveries')
    product_count = fields.Integer(
        string='Products (sent)',
        help='Distinct products on VAT-sent move lines in the month.',
    )
    sent_qty = fields.Float(string='Sent qty', digits=(16, 2))
    sent_list_amount = fields.Float(
        string='Sent amount (list price)',
        digits=(16, 2),
        help='Sum of VAT-sent qty × list price (SALESINFO mapper).',
    )
    avg_list_price = fields.Float(
        string='Avg list price (sent)',
        digits=(16, 2),
        help='Sent amount ÷ sent qty.',
    )
    fg_pool_amount = fields.Float(
        string='FG pool amount',
        digits=(16, 2),
        help='Sum of list price × qty on SO-linked FG lines (cap denominator).',
    )
    eligible_amount = fields.Float(
        string='Eligible amount',
        digits=(16, 2),
        help='Same cap basis on deliveries marked VAT API eligible.',
    )
    cap_utilization_percent = fields.Float(
        string='Eligible / FG pool %',
        digits=(16, 2),
        help='Share of FG delivery money marked eligible in the month.',
    )
    cap_headroom_percent = fields.Float(
        string='Headroom vs monthly cap',
        digits=(16, 2),
        help='Monthly cap % minus eligible/FG pool %.',
    )
