from odoo import fields, models, api


class InheritedStockValuationLayerInheritCustomStock(models.Model):
    _inherit = 'stock.valuation.layer'
    _description = 'Inherited Stock Valuation Layer Inherit Custom Stock'

    other_cost = fields.Monetary(string='Other Cost', compute='_compute_other_cost', copy=False, store=True)
    net_value = fields.Monetary(string='Net Value', compute='_compute_net_value', copy=False)

    @api.depends('product_id')
    def _compute_other_cost(self):
        for rec in self:
            # rec.other_cost = rec.product_id.other_cost
            
            # Case 1: Manufacturing - finished product
            move = rec.stock_move_id
            if move.production_id:
                rec.other_cost = 0.0

            # Case 2: Manufacturing - raw materials
            elif move.raw_material_production_id:
                rec.other_cost = move.product_id.other_cost or 0.0

            # Case 3: Delivery
            elif move.picking_type_id.code == 'outgoing':
                rec.other_cost = move.product_id.other_cost or 0.0

            # Case 4: Receipt
            elif move.picking_type_id.code == 'incoming':
                rec.other_cost = move.product_id.other_cost or 0.0

            # Case 5: Internal transfers or adjustments
            else:
                rec.other_cost = 0.0

    @api.depends('other_cost', 'unit_cost', 'quantity')
    def _compute_net_value(self):
        for rec in self:
            rec.net_value = ((rec.unit_cost + rec.other_cost) * rec.quantity)
