# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, models

_LOT_LOCATION_QUANT_FIELDS = frozenset({'location_id', 'quantity', 'lot_id'})


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def _recompute_lot_locations(self, lots=None):
        lots = lots or self.mapped('lot_id')
        if lots:
            self.env.add_to_compute(lots._fields['location_id'], lots)

    @api.model
    def _update_available_quantity(self, product_id, location_id, quantity, lot_id=None,
                                   package_id=None, owner_id=None, in_date=None):
        res = super(StockQuant, self)._update_available_quantity(
            product_id, location_id, quantity,
            lot_id=lot_id, package_id=package_id, owner_id=owner_id, in_date=in_date,
        )
        if lot_id:
            self._recompute_lot_locations(lot_id)
        return res

    @api.model
    def create(self, vals):
        quant = super(StockQuant, self).create(vals)
        if quant.lot_id:
            quant._recompute_lot_locations(quant.lot_id)
        return quant

    def write(self, vals):
        lots_before = self.mapped('lot_id')
        res = super(StockQuant, self).write(vals)
        if _LOT_LOCATION_QUANT_FIELDS.intersection(vals):
            self._recompute_lot_locations(lots_before | self.mapped('lot_id'))
        return res

    def unlink(self):
        lots = self.mapped('lot_id')
        res = super(StockQuant, self).unlink()
        if lots:
            self._recompute_lot_locations(lots)
        return res
