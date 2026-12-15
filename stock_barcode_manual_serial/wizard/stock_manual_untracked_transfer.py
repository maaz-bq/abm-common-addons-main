# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class StockManualUntrackedTransfer(models.TransientModel):
    _name = 'stock.manual.untracked.transfer'
    _description = 'Apply full quantity for non-tracked products on manual serial pickings'

    pick_ids = fields.Many2many(
        'stock.picking',
        'stock_picking_manual_untracked_rel',
        string='Transfers',
    )

    def process(self):
        for picking in self.pick_ids:
            picking._apply_manual_untracked_zero_done_quantities()
        return self.pick_ids.with_context(
            skip_manual_untracked_fill=True,
        ).button_validate()
