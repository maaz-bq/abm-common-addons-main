# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    body_component_id = fields.Many2one(
        'product.product', 'Body Component',
        help='Primary body component to scan/enter during assembly. Must be a BoM line with tracking.')
