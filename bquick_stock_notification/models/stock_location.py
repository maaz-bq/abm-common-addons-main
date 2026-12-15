from odoo import models, fields

class Location(models.Model):
    _inherit = 'stock.location'

    stock_alert_recipient_list = fields.Many2many('res.users', string='Stock Alert Recipient List')
    send_weekly_stock_alerts = fields.Boolean(string="Receive Weekly Stock Alerts", default=False)
    send_instant_stock_alerts = fields.Boolean(string="Receive Instant Stock Alerts", default=False)
