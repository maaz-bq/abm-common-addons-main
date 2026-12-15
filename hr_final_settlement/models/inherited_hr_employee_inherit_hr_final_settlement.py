# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class InheritedHrEmployeeInheritHrFinalSettlement(models.Model):
    _inherit = 'hr.employee'

    pf_settlement_status = fields.Boolean(string="PF Final Settlement Status", default=False, store=True)
    final_settlement_status = fields.Boolean(string="Final Settlement Status", default=False, store=True)
