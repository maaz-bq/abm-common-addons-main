# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""SALESINFO / PURCHASEINFO grain (picking + product code) helpers for Phase 2 drain."""

from odoo import api, models, _
from odoo.tools.float_utils import float_compare

from odoo.addons.vat_management.models.vat_api_http import product_vat_code, row_key
from odoo.addons.vat_management.models.vat_sync_constants import STATE_OPEN


QTY_FIELDS = {
    'sale': 'PRODUCT_QTY',
    'purchase': 'RECEIVE_QTY',
}


class VatTransactionGrain(models.AbstractModel):
    _name = 'vat.transaction.grain'
    _description = 'VAT transaction send grain (picking + product code)'

    @api.model
    def _active_config(self):
        return self.env['vat.api.config'].sudo().search([('active', '=', True)], limit=1)

    @api.model
    def uses_grain_states(self, target):
        config = self._active_config()
        return bool(
            config
            and config.sync_phase2_grain_states
            and target in ('sale', 'purchase')
        )

    @api.model
    def grain_complete_qty(self):
        config = self._active_config()
        return not config or config.sync_grain_complete_qty

    @api.model
    def hold_incomplete_grain(self):
        config = self._active_config()
        return not config or config.sync_hold_incomplete_grain

    @api.model
    def sync_ok_requires_qty_match(self):
        config = self._active_config()
        return not config or config.sync_ok_requires_grain_qty_match

    @api.model
    def resolve_state_anchor(self, state, wizard):
        """Return dict with picking, product, product_code, move_line (optional)."""
        MoveLine = self.env['stock.move.line'].sudo()
        Picking = self.env['stock.picking'].sudo()
        if state.res_model == 'stock.move.line' and state.res_id:
            line = MoveLine.browse(state.res_id).exists()
            if not line:
                return {}
            product = line.product_id
            code_fn = (
                wizard._vat_sale_product_code_key
                if state.target == 'sale'
                else wizard._vat_purchase_product_code_key
            )
            return {
                'picking': line.picking_id,
                'product': product,
                'product_code': code_fn(line),
                'move_line': line,
            }
        if state.res_model == 'stock.picking' and state.res_id:
            picking = Picking.browse(state.res_id).exists()
            if not picking:
                return {}
            code = (state.sub_key or '').strip()
            if not code:
                return {}
            product = self._product_for_code_on_picking(picking, code)
            return {
                'picking': picking,
                'product': product,
                'product_code': code,
                'move_line': MoveLine.browse(),
            }
        return {}

    @api.model
    def _product_for_code_on_picking(self, picking, code):
        code_upper = (code or '').upper()
        for line in picking.move_line_ids.filtered(
            lambda ml: ml.qty_done > 0 and ml.product_id
        ):
            if (product_vat_code(line.product_id) or '').upper() == code_upper:
                return line.product_id
        return self.env['product.product']

    @api.model
    def full_send_lines_for_grain(self, target, picking, product, wizard):
        """All qty-done move lines on the picking for this VAT product code (FG-filtered)."""
        if not picking or not product:
            return self.env['stock.move.line'].browse()
        if target == 'sale':
            lines = wizard._vat_sale_move_lines_same_row(
                picking.move_line_ids, product=product,
            )
        else:
            lines = wizard._vat_purchase_move_lines_same_row(
                picking.move_line_ids, product=product,
            )
        return lines.filtered(
            lambda line: (
                line.qty_done > 0
                and line.product_id
                and wizard._vat_product_is_finished_goods(line.product_id)
            )
        )

    @api.model
    def sum_qty_done(self, move_lines):
        return sum(move_lines.mapped('qty_done'))

    @api.model
    def posted_qty_from_row(self, target, row):
        field = QTY_FIELDS.get(target)
        if not field or not row:
            return 0.0
        try:
            return float(row.get(field) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    @api.model
    def posted_qty_matches_grain(self, target, row, full_lines):
        posted = self.posted_qty_from_row(target, row)
        expected = self.sum_qty_done(full_lines)
        return float_compare(posted, expected, precision_digits=2) == 0

    @api.model
    def doc_key_for_grain(self, target, row):
        return row_key(target, row) or ''

    @api.model
    def open_states_for_doc_key(self, target, doc_key):
        if not doc_key:
            return self.env['vat.sync.state'].browse()
        return self.env['vat.sync.state'].sudo().search([
            ('target', '=', target),
            ('doc_key', '=', doc_key),
            ('status', 'in', list(STATE_OPEN)),
        ])

    @api.model
    def all_states_for_doc_key(self, target, doc_key, statuses=None):
        if not doc_key:
            return self.env['vat.sync.state'].browse()
        domain = [
            ('target', '=', target),
            ('doc_key', '=', doc_key),
        ]
        if statuses is not None:
            domain.append(('status', 'in', list(statuses)))
        return self.env['vat.sync.state'].sudo().search(domain)

    @api.model
    def line_level_open_states_for_lines(self, target, line_ids):
        if not line_ids:
            return self.env['vat.sync.state'].browse()
        return self.env['vat.sync.state'].sudo().search([
            ('target', '=', target),
            ('res_model', '=', 'stock.move.line'),
            ('res_id', 'in', list(line_ids)),
            ('status', 'in', list(STATE_OPEN)),
        ])

    @api.model
    def grain_coverage_complete(self, target, full_lines, doc_key):
        """True when this drain may POST the full grain (per config and state model)."""
        if not full_lines:
            return False, _('No move lines in grain.')
        if self.uses_grain_states(target):
            open_states = self.open_states_for_doc_key(target, doc_key)
            if not open_states:
                return False, _('No open grain state for %s.') % doc_key
            return True, ''
        if not self.hold_incomplete_grain():
            return True, ''
        open_by_line = self.line_level_open_states_for_lines(target, full_lines.ids)
        covered = set(open_by_line.mapped('res_id'))
        missing = [lid for lid in full_lines.ids if lid not in covered]
        if missing:
            return False, _(
                'Grain %s: %s move line(s) lack open sync state '
                '(wait for populate or continuation).'
            ) % (doc_key, len(missing))
        return True, ''

    @api.model
    def state_picking_id(self, state, wizard):
        anchor = self.resolve_state_anchor(state, wizard)
        picking = anchor.get('picking')
        return picking.id if picking else 0