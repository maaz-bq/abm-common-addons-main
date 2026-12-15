# -*- coding: utf-8 -*-
from odoo import fields, models


class StockPickingType(models.Model):
    _inherit = 'stock.picking.type'

    flagship_shop_id = fields.Many2one(
        'flagship.shop', string='Flagship Shop',
        related='warehouse_id.flagship_shop_id', readonly=True,
    )
    flagship_role = fields.Selection([
        ('transfer', 'Transfer to Flagship'),
        ('return', 'Return to HQ'),
        ('sale', 'Sale Delivery'),
    ], copy=False)