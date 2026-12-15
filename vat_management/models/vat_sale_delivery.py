# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Sale VAT source: done outgoing ``stock.picking`` with ``vat_api_eligible`` (DEC-087)."""

from datetime import timedelta

from odoo import api, fields, models

from odoo.addons.vat_management.models.vat_sync_constants import (
    vat_finished_goods_product_domain,
)


class VatSaleDelivery(models.AbstractModel):
    _name = 'vat.sale.delivery'
    _description = 'VAT sale send source (delivery move lines)'

    @api.model
    def _delivery_date_done_bounds(self, date_from, date_to):
        """Inclusive calendar dates on ``stock.picking.date_done``."""
        start = fields.Datetime.to_datetime(date_from)
        end = fields.Datetime.to_datetime(date_to) + timedelta(days=1, microseconds=-1)
        return (
            fields.Datetime.to_string(start),
            fields.Datetime.to_string(end),
        )

    @api.model
    def sale_move_line_domain(self, picking_ids=None, date_from=None, date_to=None):
        """Domain for ``stock.move.line`` rows to POST as SALESINFO."""
        domain = [
            ('picking_id.vat_api_eligible', '=', True),
            ('picking_id.state', '=', 'done'),
            ('picking_id.picking_type_id.code', '=', 'outgoing'),
            ('qty_done', '>', 0),
            ('product_id', '!=', False),
            vat_finished_goods_product_domain('product_id'),
            ('sale_sync_ok', '=', False),
        ]
        if picking_ids:
            domain.append(('picking_id', 'in', list(picking_ids)))
        if date_from and date_to:
            dt_start, dt_end = self._delivery_date_done_bounds(date_from, date_to)
            domain.extend([
                ('picking_id.date_done', '>=', dt_start),
                ('picking_id.date_done', '<=', dt_end),
            ])
        return domain

    @api.model
    def sale_tracked_move_line_domain(self, picking_ids=None):
        """Same scope as :meth:`sale_move_line_domain` but includes synced lines."""
        domain = self.sale_move_line_domain(picking_ids=picking_ids)
        return [leaf for leaf in domain if leaf[0] != 'sale_sync_ok']

    @api.model
    def sale_move_line_ids(self, pickings=None):
        MoveLine = self.env['stock.move.line'].sudo()
        picking_ids = pickings.ids if pickings else None
        return MoveLine.search(
            self.sale_move_line_domain(picking_ids=picking_ids),
            order='picking_id, id',
        ).ids
