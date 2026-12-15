# -*- coding: utf-8 -*-
from odoo import models


class Product(models.Model):
    _inherit = 'product.product'

    def read_product_and_package(self, lot_ids=False, fetch_product=False,
                                 location_id=False):
        """Scope quant lookup to source location when the barcode client passes it."""
        if not location_id:
            return super(Product, self).read_product_and_package(
                lot_ids=lot_ids, fetch_product=fetch_product,
            )
        res = super(Product, self).read_product_and_package(
            lot_ids=False, fetch_product=fetch_product,
        )
        if lot_ids:
            quant = self.env['stock.quant'].search_read(
                [
                    ('lot_id', 'in', lot_ids),
                    ('product_id', '=', self.id),
                    ('location_id', 'child_of', location_id),
                    ('quantity', '>', 0),
                ],
                ['package_id', 'owner_id'],
                limit=1,
            )
            if quant:
                res['quant'] = quant[0]
        return res
