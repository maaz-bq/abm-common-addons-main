from odoo import models, fields


class InheritedStockMoveLineInheritCustomSale(models.Model):
    _inherit = 'stock.move.line'
    _description = "Inherited Stock Move Line Inherit Custom Sale"

    act_available_stock = fields.Float(string='Available Stock', related='move_id.act_available_stock', digits='Product Unit of Measure')
