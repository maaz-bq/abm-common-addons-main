from odoo import api, fields, models


class PartnerMovement(models.Model):
    _name = 'partner.movement'
    _description = 'Partner Location'
    employee_id = fields.Many2one('hr.employee', string='Employee Id', required=True)
    partner_id = fields.Many2one('res.partner', string='Partner Id')
    latitude = fields.Float(string='Latitude')
    longitude = fields.Float(string='Longitude')
    area = fields.Char(string='Area', size=200)
    record_time = fields.Datetime(string='Time', help='Date time when location is captured')
    notes = fields.Char(string='Notes')
    department_id = fields.Many2one('hr.department', string='Department')
