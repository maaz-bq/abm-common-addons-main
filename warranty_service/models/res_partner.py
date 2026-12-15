# -*- coding: utf-8 -*-

from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_warranty_intercompany = fields.Boolean(
        string='Warranty Intercompany',
        help='Set for WBL, AEL, and GDL partners. HRMS marks warranty records as '
             'intercompany and blocks Bondhu activation until an external sale occurs.',
    )
