from odoo import api, fields, models
from odoo.addons.helper import validator

class HrBank(models.Model):
    _name = 'hr.bank'
    _description = 'hr.bank'
    
    name = fields.Char(string="Name",size=100,required=1)
    
    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()
            
    @api.constrains('name')
    def _check_unique_constraint_name(self):
        msg = 'Name "%s"' % self.name
        envobj = self.env['hr.bank']
        conditionlist = [('name', '=', self.name)]
        validator.check_duplicate_value(self, envobj, conditionlist, msg)
        