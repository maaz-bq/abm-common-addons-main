from odoo import models, fields, api


class InheritedStockMoveInheritCustomManufactureOrder(models.Model):
    _inherit = 'stock.move'

    components_available_stock = fields.Float(string='On Hand Stock')

    # @api.onchange('product_id')
    # def _compute_components_available_stock(self):
    #     if self.raw_material_production_id:
    #         for rec in self:
    #             if rec.product_id:
    #                 available_qty = rec.product_id.with_context(
    #                     {'location': rec.raw_material_production_id.location_src_id.id}).qty_available
    #                 rec.components_available_stock = available_qty
    #             else:
    #                 rec.components_available_stock = 0

    def name_get(self):
        res = []
        for move in self:
            res.append((move.id, '%s' % (
                move.product_id.name)))
        return res
