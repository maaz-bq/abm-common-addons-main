# -*- coding: utf-8 -*-

from odoo import fields, models, _


class ProductTagsWizard(models.TransientModel):
    _name = 'product.tags.wizard'
    _description = 'Product Tags Wizard'

    product_tags_ids = fields.Many2many(
        'product.tags', string='Product Tags', help='Product Tags')

    product_ids = fields.Many2many(
        'product.template', string='Products', readonly=True)

    def action_apply_product_tags(self):
        products = self.product_ids or self.env['product.template'].browse(
            self.env.context.get('active_ids'))
        pro_tag_ids = self.product_tags_ids.ids
        for product in products:
            product.write({'product_tags_ids': [(6, 0, pro_tag_ids)]})
