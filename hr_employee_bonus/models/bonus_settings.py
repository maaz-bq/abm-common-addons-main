from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError

class HrBonusSettings(models.Model):
    """ To create probation period length """
    _name = 'hr.bonus.settings'
    _description = 'hr.bonus.settings'

    head_id = fields.Many2one('hr.employee.bonus.type', string='Settings', required=True, ondelete="cascade")

    settings_type = fields.Selection([
        ('serv_len', 'Length of service'),
        ('emp_type', 'Employee Type'),
        ('serv_len_emp_type', 'Length of Service and Employee Type'),
    ], string='Settings Type', related='head_id.settings_type')

    employee_type_id = fields.Many2one('hr.employee.type', string='Employee Type', groups="hr.group_hr_user", track_visibility='onchange')

    days_from = fields.Integer(string='From (Days)', size=5, default=0, track_visibility='onchange')
    days_to = fields.Integer(string='To (Days)', size=5, default=0, track_visibility='onchange')
    reference = fields.Char(string='References')

    based_on_type = fields.Selection([
        ('gross', 'Gross'),
        ('basic', 'Basic'),
    ], string='Based On', required=True, default='gross', track_visibility='onchange')
    amount_percentage = fields.Float(string='Percentage(%)', size=3, default=0, required=True, track_visibility='onchange')

    @api.onchange('amount_percentage')
    def _onchange_amount_negative_check(self):
        for rec in self:
            if rec.amount_percentage < 0:
                raise ValidationError("Value cannot be negative value")