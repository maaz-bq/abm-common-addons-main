# -*- coding: utf-8 -*-
from odoo import models


class StockImmediateTransfer(models.TransientModel):
    _inherit = 'stock.immediate.transfer'

    def process(self):
        if self.pick_ids._flagship_process_with_sudo():
            return super(StockImmediateTransfer, self.sudo()).process()
        return super(StockImmediateTransfer, self).process()


class StockBackorderConfirmation(models.TransientModel):
    _inherit = 'stock.backorder.confirmation'

    def process(self):
        if self.pick_ids._flagship_process_with_sudo():
            return super(StockBackorderConfirmation, self.sudo()).process()
        return super(StockBackorderConfirmation, self).process()

    def process_cancel_backorder(self):
        if self.pick_ids._flagship_process_with_sudo():
            return super(StockBackorderConfirmation, self.sudo()).process_cancel_backorder()
        return super(StockBackorderConfirmation, self).process_cancel_backorder()