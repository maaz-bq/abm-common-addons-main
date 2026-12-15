from odoo import models, fields, api


class InheritedStockMoveInheritCustomSale(models.Model):
    _inherit = 'stock.move'
    _description = "Inherited Stock Move Inherit Custom Sale"

    act_available_stock = fields.Float(string='Available Stock', compute='_compute_act_available_stock', digits='Product Unit of Measure')

    @api.depends('available_stock')
    def _compute_act_available_stock(self):
        for rec in self:
            reserve_stock = self.env['sale.order.line'].search(
                [('product_id', '=', rec.product_id.id), ('order_id.is_reserved_stock', '=', True),
                 ('order_id.shop_id', '=', rec.location_id.id)])
            rec.act_available_stock = rec.available_stock - sum(reserve_stock.mapped('order_reserve_stock'))
