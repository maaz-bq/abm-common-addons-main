# -*- coding: utf-8 -*-
from odoo import models


class StockBackorderConfirmation(models.TransientModel):
    _inherit = 'stock.backorder.confirmation'

    def _process(self, cancel_backorder=False):
        self.pick_ids._check_partial_package_scans()
        return super(StockBackorderConfirmation, self)._process(
            cancel_backorder=cancel_backorder,
        )
