from odoo import api, fields, models
from odoo.addons.helper import validator


class HrEmployeeContactRelation(models.Model):
    _name = 'hr.employee.contact.relation'
    _description = 'hr.employee.contact.relation'
    _order='name'
    
    name = fields.Char(string="Name", required=True, size=100)
    
    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    @api.constrains('name')
    def _check_unique_constraint_name(self):
        msg = 'Name "%s"' % self.name
        envobj = self.env['hr.employee.contact.relation']
        conditionlist = [('name', '=', self.name)]
        validator.check_duplicate_value(self, envobj, conditionlist, msg)
