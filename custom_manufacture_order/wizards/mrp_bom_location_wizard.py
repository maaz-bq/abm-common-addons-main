from odoo import fields, models, _, api


class MrpBomLocationWizard(models.TransientModel):
    _name = "mrp.bom.location.wizard"
    _description = "MRP BOM Location Wizard"

    location_id = fields.Many2one('stock.location', string='Location', domain="[('usage', '=', 'internal')]")

    def action_confirm(self):
        active_obj = self.env['mrp.bom'].search([('id', '=', self.env.context.get('active_id'))], limit=1)
        location_id = self.location_id.id
        active_obj.location_id = location_id
        for rec in active_obj.bom_line_ids:
            reserve_stock = self.env['sale.order.line'].search(
                [('product_id', '=', rec.product_id.id), ('order_id.is_reserved_stock', '=', True),
                 ('order_id.shop_id', '=', location_id)])
            if rec.product_id:
                available_qty = rec.product_id.with_context({'location': location_id}).qty_available
                rec.available_stock = available_qty
                rec.act_available_stock = rec.available_stock - sum(reserve_stock.mapped('order_reserve_stock'))
            else:
                rec.available_stock = 0
                rec.act_available_stock = 0




