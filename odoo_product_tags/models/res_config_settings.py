# -*- coding: utf-8 -*-

from ast import literal_eval

from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    product_tags_ids = fields.Many2many(
        'product.tags', string='Default Product Tags')

    def set_values(self):
        res = super(ResConfigSettings, self).set_values()
        self.env['ir.config_parameter'].sudo().set_param(
            'odoo_product_tags.product_tags_ids',
            str(self.product_tags_ids.ids),
        )
        return res

    @api.model
    def get_values(self):
        res = super(ResConfigSettings, self).get_values()
        pro_tag_ids = self.env['ir.config_parameter'].sudo().get_param(
            'odoo_product_tags.product_tags_ids')
        if pro_tag_ids:
            res['product_tags_ids'] = [(6, 0, literal_eval(pro_tag_ids))]
        return res
