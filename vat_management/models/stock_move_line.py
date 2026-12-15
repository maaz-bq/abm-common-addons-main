# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models
from odoo.addons.vat_management.models.vat_api_http import product_vat_code


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    sale_sync_ok = fields.Boolean(
        string='VAT Sale Sync OK',
        default=False,
        copy=False,
        index=True,
        help='True after a successful VAT API sale send for this delivery move line.',
    )
    purchase_sync_ok = fields.Boolean(
        string='VAT Purchase Sync OK',
        default=False,
        copy=False,
        index=True,
        help='True after a successful VAT API purchase send for this receipt move line.',
    )
    picking_partner_id = fields.Many2one(
        related='picking_id.partner_id',
        string='Customer',
        readonly=True,
    )
    picking_date_done = fields.Datetime(
        related='picking_id.date_done',
        string='Delivery Done',
        readonly=True,
    )
    vat_sale_sent_at = fields.Datetime(
        string='VAT Sent Date',
        compute='_compute_vat_sale_sent_info',
        help='When Phase 2 sync state last marked this line sent OK.',
    )
    vat_sale_sent_unit_price = fields.Float(
        string='Sent Unit Price',
        digits=(16, 2),
        compute='_compute_vat_sale_sent_info',
        help='UNIT_PRICE stored on vat.sync.state at successful POST (empty until snapshot; run backfill for legacy sends).',
    )
    vat_sale_sent_amount = fields.Float(
        string='Sent Line Amount',
        digits=(16, 2),
        compute='_compute_vat_sale_sent_info',
        help='Stored sent line amount at POST (empty until snapshot; run backfill for legacy sends).',
    )
    vat_purchase_sent_at = fields.Datetime(
        string='VAT Purchase Sent Date',
        compute='_compute_vat_purchase_sent_info',
    )
    vat_purchase_sent_unit_price = fields.Float(
        string='Sent PO Unit Price',
        digits=(16, 2),
        compute='_compute_vat_purchase_sent_info',
        help='UNIT_PRICE stored on vat.sync.state at successful POST (empty until snapshot; run backfill for legacy sends).',
    )
    vat_purchase_sent_amount = fields.Float(
        string='Sent PO Line Amount',
        digits=(16, 2),
        compute='_compute_vat_purchase_sent_info',
        help='Stored sent line amount at POST (empty until snapshot; run backfill for legacy sends).',
    )

    @api.depends('sale_sync_ok')
    def _compute_vat_sale_sent_info(self):
        synced = self.filtered('sale_sync_ok')
        state_by_line = self.env['vat.sync.state']._sale_sent_state_by_line_ids(
            synced.ids,
        )
        for line in self:
            if not line.sale_sync_ok:
                line.vat_sale_sent_at = False
                line.vat_sale_sent_unit_price = 0.0
                line.vat_sale_sent_amount = 0.0
                continue
            sync_state = state_by_line.get(line.id)
            line.vat_sale_sent_at = sync_state.sent_at if sync_state else False
            if sync_state and sync_state.sent_price_snapshot:
                line.vat_sale_sent_unit_price = sync_state.sent_unit_price
                line.vat_sale_sent_amount = sync_state.sent_line_amount
            else:
                line.vat_sale_sent_unit_price = 0.0
                line.vat_sale_sent_amount = 0.0

    @api.depends('purchase_sync_ok')
    def _compute_vat_purchase_sent_info(self):
        synced = self.filtered('purchase_sync_ok')
        state_by_line = self.env['vat.sync.state']._purchase_sent_state_by_line_ids(
            synced.ids,
        )
        for line in self:
            if not line.purchase_sync_ok:
                line.vat_purchase_sent_at = False
                line.vat_purchase_sent_unit_price = 0.0
                line.vat_purchase_sent_amount = 0.0
                continue
            sync_state = state_by_line.get(line.id)
            line.vat_purchase_sent_at = sync_state.sent_at if sync_state else False
            if sync_state and sync_state.sent_price_snapshot:
                line.vat_purchase_sent_unit_price = sync_state.sent_unit_price
                line.vat_purchase_sent_amount = sync_state.sent_line_amount
            else:
                line.vat_purchase_sent_unit_price = 0.0
                line.vat_purchase_sent_amount = 0.0

    @api.model
    def _vat_set_sale_sync_ok_lines(self, move_lines):
        to_mark = move_lines.sudo().filtered(lambda line: not line.sale_sync_ok)
        if to_mark:
            to_mark.write({'sale_sync_ok': True})
            to_mark.mapped('picking_id')._vat_recompute_vat_api_sent()
        return to_mark

    @api.model
    def _vat_move_lines_for_sale_keys(self, codes):
        """Resolve ``ORDERNO|PRODUCT_CODE`` keys to delivery move lines."""
        pairs = []
        for code in codes:
            text = (code or '').strip()
            if not text or '|' not in text:
                continue
            orderno, product_code = text.split('|', 1)
            orderno = orderno.strip()
            product_code = product_code.strip()
            if orderno and product_code:
                pairs.append((orderno, product_code))
        if not pairs:
            return self.browse()
        picking_names = list({pair[0] for pair in pairs})
        pickings = self.env['stock.picking'].sudo().search([
            ('name', 'in', picking_names),
            ('state', '=', 'done'),
        ])
        if not pickings:
            return self.browse()
        wanted = {(name.upper(), code.upper()) for name, code in pairs}
        matched = self.browse()
        for line in pickings.mapped('move_line_ids').filtered(
            lambda item: item.qty_done > 0 and item.product_id and not item.sale_sync_ok
        ):
            code = product_vat_code(line.product_id)
            key = ((line.picking_id.name or '').strip().upper(), (code or '').upper())
            if key in wanted:
                matched |= line
        return matched

    @api.model
    def _vat_set_sale_sync_ok_by_codes(self, codes):
        lines = self._vat_move_lines_for_sale_keys(codes)
        return self._vat_set_sale_sync_ok_lines(lines)

    @api.model
    def _vat_set_purchase_sync_ok_lines(self, move_lines):
        to_mark = move_lines.sudo().filtered(lambda line: not line.purchase_sync_ok)
        if to_mark:
            to_mark.write({'purchase_sync_ok': True})
            to_mark.mapped('picking_id')._vat_recompute_vat_api_sent()
        return to_mark

    def write(self, vals):
        result = super(StockMoveLine, self).write(vals)
        if 'sale_sync_ok' in vals or 'purchase_sync_ok' in vals:
            self.mapped('picking_id')._vat_recompute_vat_api_sent()
        return result

    @api.model
    def _vat_move_lines_for_purchase_keys(self, codes):
        """Resolve ``CHALLAN_BENO|ITEM_CODE`` keys to receipt move lines."""
        pairs = []
        for code in codes:
            text = (code or '').strip()
            if not text or '|' not in text:
                continue
            challan, item_code = text.split('|', 1)
            challan = challan.strip()
            item_code = item_code.strip()
            if challan and item_code:
                pairs.append((challan, item_code))
        if not pairs:
            return self.browse()
        picking_names = list({pair[0] for pair in pairs})
        pickings = self.env['stock.picking'].sudo().search([
            ('name', 'in', picking_names),
            ('state', '=', 'done'),
            ('picking_type_id.code', '=', 'incoming'),
        ])
        if not pickings:
            return self.browse()
        wanted = {(name.upper(), code.upper()) for name, code in pairs}
        matched = self.browse()
        for line in pickings.mapped('move_line_ids').filtered(
            lambda item: item.qty_done > 0 and item.product_id and not item.purchase_sync_ok
        ):
            code = product_vat_code(line.product_id)
            key = ((line.picking_id.name or '').strip().upper(), (code or '').upper())
            if key in wanted:
                matched |= line
        return matched

    @api.model
    def _vat_set_purchase_sync_ok_by_codes(self, codes):
        lines = self._vat_move_lines_for_purchase_keys(codes)
        return self._vat_set_purchase_sync_ok_lines(lines)
