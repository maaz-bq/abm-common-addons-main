# -*- coding: utf-8 -*-
from odoo import api, models, _
from odoo.exceptions import UserError


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.constrains('product_id', 'order_id')
    def _check_flagship_product_catalog(self):
        if self.env.su:
            return
        for line in self.filtered(lambda l: l.order_id.flagship_shop_id and l.product_id):
            if not line.product_id.is_flagship:
                raise UserError(_(
                    'Only flagship products can be sold on flagship sales orders.'
                ))