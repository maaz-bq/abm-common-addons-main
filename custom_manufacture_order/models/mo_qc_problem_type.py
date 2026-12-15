from datetime import datetime, timedelta
from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator


class MoQCProblemType(models.Model):
    _name = 'mo.qc.problem.type'
    _description = 'MO WC Problem'
    _rec_name = 'type_name'
    
    type_name = fields.Char(string='Name')
    active = fields.Boolean(string="Active", default = True)

    @api.constrains('type_name')
    def _check_unique_constraint_type_name(self):
        for rec in self:
            msg = 'Type "%s"' % rec.type_name
            envobj = self.env['mo.qc.problem.type']
            conditionlist = [('type_name', '=', rec.type_name)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)





