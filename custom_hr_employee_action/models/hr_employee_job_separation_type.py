# coding=utf-8
from odoo import fields, models, api
from odoo.addons.helper import validator


class HREmployeeJobSeparationType(models.Model):
    """ Employee Job Separation Type """
    _name = 'hr.employee.job.separation.type'
    _description = 'hr.employee.job.separation.type'
    _rec_name = 'name'
    
    name = fields.Char(string="Name", required=True)
    employee_archive = fields.Boolean(string="Employee Archive?", default=True)

    @api.onchange("name")
    def _onchange_name(self):
        """ Remove space from name """
        if self.name:
            self.name = str(self.name).strip()

    # @api.multi
    @api.constrains('name')
    def _check_unique_constraint(self):
        """ Check unique name """
        msg = "Name " + self.name
        envobj = self.env['hr.employee.job.separation.type']
        conditionlist = [('name', '=ilike', self.name)]
    
        validator.check_duplicate_value(self, envobj, conditionlist, msg)
        

