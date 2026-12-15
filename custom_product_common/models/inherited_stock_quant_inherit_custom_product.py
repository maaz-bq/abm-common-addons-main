from odoo import fields, models, api, _


class InheritedStockQuantInheritCustomProduct(models.Model):
    _inherit = 'stock.quant'

    brand_id = fields.Many2one('product.brand', related="product_tmpl_id.brand")
    item_group_id = fields.Many2one('product.item.group', related="product_tmpl_id.product_item_group_id")
    item_group_type_id = fields.Many2one('product.item.group.type', related="product_tmpl_id.product_item_group_type_id")
    categ_id = fields.Many2one('product.category', related="product_tmpl_id.categ_id")

    def create(self, vals):
        if 'other_cost_rate' not in vals:
            vals['other_cost_rate'] = 0
        return super(InheritedStockQuantInheritCustomProduct, self).create(vals)
