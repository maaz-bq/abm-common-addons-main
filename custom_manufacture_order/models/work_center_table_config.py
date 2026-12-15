from datetime import datetime, timedelta
from odoo import models, fields, _, api
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.helper import validator


class WorkCenterTableConfig(models.Model):
    _name = 'work.center.table.config'
    _description = 'Work Center Table Config'

    name = fields.Char(string='Name')
    active = fields.Boolean(string="Active", default = True)

    @api.constrains('name')
    def _check_unique_constraint_name(self):
        for rec in self:
            msg = 'Name "%s"' % rec.name
            envobj = self.env['work.center.table.config']
            conditionlist = [('name', '=', rec.name)]
            validator.check_duplicate_value(rec, envobj, conditionlist, msg)





