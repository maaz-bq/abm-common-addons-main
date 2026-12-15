# -*- coding: utf-8 -*-

from random import randint

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductTags(models.Model):
    _name = 'product.tags'
    _description = 'Product Tags'
    _rec_name = 'name'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    def _random_color(self):
        return randint(1, 11)

    name = fields.Char(required=True, copy=False, string='Name')
    description = fields.Text(string='Description', translate=True)
    tag_color = fields.Integer(string='Tag Color', default=_random_color)
    vat_finished_goods = fields.Boolean(string='VAT - Finished Goods')
    vat_raw_materials = fields.Boolean(string='VAT - Raw Materials')
    product_tmpl_ids = fields.Many2many(
        'product.template',
        'product_tags_product_template_rel',
        'tag_id',
        'product_tmpl_id',
        string='Products',
    )

    @api.onchange('vat_finished_goods')
    def _onchange_vat_finished_goods(self):
        if self.vat_finished_goods:
            self.vat_raw_materials = False

    @api.onchange('vat_raw_materials')
    def _onchange_vat_raw_materials(self):
        if self.vat_raw_materials:
            self.vat_finished_goods = False

    @api.constrains('vat_finished_goods', 'vat_raw_materials')
    def _check_vat_flags(self):
        for tag in self:
            if tag.vat_finished_goods and tag.vat_raw_materials:
                raise ValidationError(_(
                    'A product tag can be VAT - Finished Goods or VAT - Raw Materials, not both.'
                ))
