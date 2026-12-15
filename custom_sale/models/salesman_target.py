import datetime

from odoo import fields, models, api


class SalesmanTarget(models.Model):
    _name = "salesman.target"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Salesman Target"

    year = fields.Selection(
        [(str(yearno), str(yearno)) for yearno in range(2021, ((datetime.date.today().year) + 5))],
        default=datetime.date.today().year, string='Year')

    month = fields.Selection([
        ('01', 'January'),
        ('02', 'February'),
        ('03', 'March'),
        ('04', 'April'),
        ('05', 'May'),
        ('06', 'June'),
        ('07', 'July'),
        ('08', 'August'),
        ('09', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December'),
    ], string='Month', default='01')
    user_id = fields.Many2one('res.users', string='Salesperson')
    target_amt = fields.Float(string='Target Amount', default=0, track_visibility='always')
