# -*- coding: utf-8 -*-
import datetime
from datetime import datetime, timedelta
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.addons.helper import validator


class CRMTypeSettings(models.Model):
    _name = 'crm.type.settings'
    _description = 'CRM Type Settings'
    _order = "name asc"

    name =  fields.Char(string='Name', required=True)
    active = fields.Boolean(default=True)

    @api.constrains('name')
    def _check_unique_constraint_type_name(self):
        for rec in self:
            name = '"%s"' % rec.name
            envobj = self.env['crm.type.settings']
            conditionlist = [('name', '=', rec.name),'|',('active', '=', True),('active', '=', False)]
            validator.check_duplicate_value(rec, envobj, conditionlist, name)
