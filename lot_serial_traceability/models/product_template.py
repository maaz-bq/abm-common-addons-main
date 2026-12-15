# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_assembly = fields.Boolean(
        string='Is Assembly',
        default=False,
        help='Enable when this product is used as an assembly item.')

    serial_lot_rule_id = fields.Many2one(
        'serial.lot.rule', 'Serial/Lot Rule',
        company_dependent=True,
        help='Rule used when pre-generating serials or lots for this product.')
