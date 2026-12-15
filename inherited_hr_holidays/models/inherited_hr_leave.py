from odoo import api, fields, models, exceptions, _


class HolidaysAllocation(models.Model):
    """ Inherited leave allocation"""
    _inherit = 'hr.leave'

    company_id = fields.Many2one('res.company',related="employee_id.company_id", string="Company", store=True)
    id_card_no = fields.Char(string="Employee ID", size=20, related='employee_id.id_card_no')
    device_user_id = fields.Char(string='Biometric Device ID', size=8, related='employee_id.device_user_id')