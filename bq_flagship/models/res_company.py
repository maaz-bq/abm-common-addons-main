# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    flagship_default_analytic_group_id = fields.Many2one(
        'account.analytic.group',
        string='Default Flagship Analytic Group',
        help='Head analytic group (e.g. Heron) used when creating new flagship shops.',
    )