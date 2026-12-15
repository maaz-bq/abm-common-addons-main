# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = 'stock.move'

    # Non-stored: storing would recompute every stock.move on module install (MemoryError on large DBs).
    flagship_shop_id = fields.Many2one(
        'flagship.shop', related='picking_id.flagship_shop_id', readonly=True,
    )

    def _flagship_move_operator(self):
        self.ensure_one()
        user = self.env.user
        picking = self.picking_id
        return (
            picking
            and user.has_group('bq_flagship.group_flagship_user')
            and not user.has_group('stock.group_stock_user')
            and picking.flagship_shop_id
            and user in picking.flagship_shop_id.user_ids
        )

    def write(self, vals):
        qty_keys = {'quantity_done', 'move_line_ids'}
        if qty_keys.intersection(vals):
            operator_moves = self.filtered(lambda m: m._flagship_move_operator())
            other = self - operator_moves
            res = True
            if other:
                res = super(StockMove, other).write(vals)
            if operator_moves:
                res = super(StockMove, operator_moves.sudo()).write(vals) and res
            return res
        return super(StockMove, self).write(vals)

    @api.onchange('product_id')
    def _compute_available_stock(self):
        """GDL custom_stock uses qty_available (MRP kit); shop users use quants at shop."""
        user = self.env.user
        if (
            user.has_group('bq_flagship.group_flagship_user')
            and not user.has_group('stock.group_stock_user')
        ):
            Quant = self.env['stock.quant']
            for rec in self:
                if not rec.picking_id or not rec.product_id:
                    rec.available_stock = 0.0
                    continue
                picking = rec.picking_id
                if (
                    picking.flagship_role == 'transfer'
                    or picking.purchase_id
                    or picking.picking_type_code == 'incoming'
                ):
                    location = picking.location_dest_id
                else:
                    location = picking.location_id
                quants = Quant.search([
                    ('product_id', '=', rec.product_id.id),
                    ('location_id', '=', location.id),
                ])
                rec.available_stock = sum(quants.mapped('quantity'))
            return
        return super(StockMove, self)._compute_available_stock()