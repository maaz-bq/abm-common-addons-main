# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SerialLotRule(models.Model):
    _name = 'serial.lot.rule'
    _description = 'Serial/Lot Generation Rule'
    _check_company_auto = True

    name = fields.Char('Name', required=True)
    prefix = fields.Char('Prefix', default='')
    sequence_id = fields.Many2one(
        'ir.sequence', 'Sequence',
        domain="[('code', 'ilike', 'lot')]",
        help='Sequence used to generate the numeric part of serial/lot names.')
    suffix = fields.Char('Suffix', default='')
    product_ids = fields.Many2many(
        'product.template', 'serial_lot_rule_product_rel',
        'rule_id', 'product_tmpl_id', string='Products',
        domain=[('type', 'in', ['product', 'consu'])],
        help='Products this rule applies to. Leave empty to assign from product form.')
    company_id = fields.Many2one(
        'res.company', 'Company', default=lambda self: self.env.company,
        ondelete='cascade')

    def _next_value(self):
        """Return next generated name (prefix + sequence next + suffix)."""
        self.ensure_one()
        seq = self.sequence_id
        if seq:
            num = seq.next_by_id()
            return (self.prefix or '') + (num or '') + (self.suffix or '')
        return (self.prefix or '') + (self.suffix or '')
