# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Purchase VAT source: done incoming receipts with ``vat_api_eligible``."""

from datetime import timedelta

from odoo import api, fields, models

from odoo.addons.vat_management.models.vat_sync_constants import (
    vat_finished_goods_product_domain,
)


class VatPurchaseReceipt(models.AbstractModel):
    _name = 'vat.purchase.receipt'
    _description = 'VAT purchase send source (receipt move lines)'

    @api.model
    def _receipt_date_done_bounds(self, date_from, date_to):
        """Inclusive calendar dates on ``stock.picking.date_done``."""
        start = fields.Datetime.to_datetime(date_from)
        end = fields.Datetime.to_datetime(date_to) + timedelta(days=1, microseconds=-1)
        return (
            fields.Datetime.to_string(start),
            fields.Datetime.to_string(end),
        )

    @api.model
    def purchase_move_line_domain(self, picking_ids=None, date_from=None, date_to=None):
        """Domain for ``stock.move.line`` rows to POST as PURCHASEINFO."""
        domain = [
            ('picking_id.vat_api_eligible', '=', True),
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'incoming'),
            ('picking_id.purchase_id', '!=', False),
            ('qty_done', '>', 0),
            ('product_id', '!=', False),
            vat_finished_goods_product_domain('product_id'),
            ('move_id.purchase_line_id', '!=', False),
            ('purchase_sync_ok', '=', False),
        ]
        if picking_ids:
            domain.append(('picking_id', 'in', list(picking_ids)))
        if date_from and date_to:
            dt_start, dt_end = self._receipt_date_done_bounds(date_from, date_to)
            domain.extend([
                ('picking_id.date_done', '>=', dt_start),
                ('picking_id.date_done', '<=', dt_end),
            ])
        return domain

    @api.model
    def purchase_tracked_move_line_domain(self, picking_ids=None):
        """Same scope as :meth:`purchase_move_line_domain` but includes synced lines."""
        domain = self.purchase_move_line_domain(picking_ids=picking_ids)
        return [leaf for leaf in domain if leaf[0] != 'purchase_sync_ok']

    @api.model
    def purchase_move_line_ids(self, pickings=None):
        MoveLine = self.env['stock.move.line'].sudo()
        picking_ids = pickings.ids if pickings else None
        return MoveLine.search(
            self.purchase_move_line_domain(picking_ids=picking_ids),
            order='picking_id, id',
        ).ids