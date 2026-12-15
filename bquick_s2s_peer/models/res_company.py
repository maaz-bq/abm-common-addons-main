# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    s2s_instance_id = fields.Many2one(
        's2s.instance',
        string='S2S Instance',
        ondelete='restrict',
        help='Which S2S instance this company belongs to. '
             'Feature modules use this to route work to the right database.',
    )
