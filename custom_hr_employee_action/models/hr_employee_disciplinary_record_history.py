# coding=utf-8
from odoo import models, fields


class HrEmployeeDisciplinaryRecordHistory(models.Model):
    """ Employee disciplinary record history Model """

    _name = 'hr.employee.disciplinary.record.history'
    _description = "Employee Disciplinary Record"

    # ondelete = 'set null'
    employee_id = fields.Many2one('hr.employee', string='Employee Name', required=True, ondelete='cascade')
    # ondelete = 'set null'
    disciplinary_type_id = fields.Many2one('hr.employee.disciplinary.type', string='Type', required=True, ondelete='cascade')
    effective_date = fields.Date(string="Date", required=True)
    description = fields.Text(string="Description")
