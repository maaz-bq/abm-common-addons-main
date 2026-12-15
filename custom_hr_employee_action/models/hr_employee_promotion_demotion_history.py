# coding=utf-8
from odoo import fields, models, api, exceptions, _


class HrEmployeePromotionDemotionHistory(models.Model):
    """ Model to keep record of employee Promotion and or demotion history """

    _name = 'hr.employee.promotion.demotion.history'
    _description = 'Employee Promotion/Demotion History'

    head_id = fields.Many2one('hr.employee', string='Employee Promotion Demotion', required=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', string='Employee Name', required=True)
    department_id = fields.Many2one('hr.department', readonly=True, string="Previous Department")
    job_position = fields.Many2one('hr.job', string="Previous Designation", store=True)
    to_department_id = fields.Many2one('hr.department', string='New Department')
    to_designation = fields.Many2one('hr.job', string='New Designation', required=False)
    # to_designation = fields.Many2one('hr.job', string="New Designation", required=True)
    type = fields.Selection([
        ('promotion', 'Promotion'),
        ('demotion', 'Demotion'),
        ('re_designation', 'Re-Designation')
    ], string='Type', required=True, default='')
    effective_date = fields.Date(string="Effective Date", required=True,
                                 help="From when this promotion or demotion will be active")
