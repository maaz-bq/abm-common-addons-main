# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class StockDuplicateValuationCleanup(models.AbstractModel):
    _name = 'stock.duplicate.valuation.cleanup'
    _description = 'Detect duplicate stock valuation journal entries'

    @api.model
    def find_duplicate_rows(self, date_from, date_to, company_id):
        """Return candidate duplicate STJ/SVL rows (second of each pair).

        Keeps the oldest account.move per stock.move; proposes cancelling the
        newer posted duplicate journal (valuation layers are left unchanged).
        """
        if date_from > date_to:
            raise UserError(_('Start date must be on or before end date.'))

        currency = self.env['res.company'].browse(company_id).currency_id
        amount_tolerance = currency.rounding or 0.01

        self.env.cr.execute(
            """
            SELECT
                sm.id AS move_id,
                sm.picking_id,
                sm.product_id,
                sp.name AS picking_name,
                am_keep.id AS keep_am_id,
                am_remove.id AS remove_am_id,
                am_keep.name AS keep_am_name,
                am_remove.name AS remove_am_name,
                am_remove.amount_total AS duplicate_amount,
                svl_remove.id AS remove_svl_id
            FROM stock_move sm
            JOIN stock_picking sp ON sp.id = sm.picking_id
            JOIN LATERAL (
                SELECT id, name, amount_total
                FROM account_move
                WHERE stock_move_id = sm.id
                  AND type = 'entry'
                  AND state = 'posted'
                ORDER BY id
                LIMIT 1
            ) am_keep ON TRUE
            JOIN LATERAL (
                SELECT id, name, amount_total
                FROM account_move
                WHERE stock_move_id = sm.id
                  AND type = 'entry'
                  AND state = 'posted'
                ORDER BY id
                OFFSET 1 LIMIT 1
            ) am_remove ON TRUE
            JOIN LATERAL (
                SELECT id, value
                FROM stock_valuation_layer
                WHERE stock_move_id = sm.id
                ORDER BY id
                OFFSET 1 LIMIT 1
            ) svl_remove ON TRUE
            JOIN LATERAL (
                SELECT id, value
                FROM stock_valuation_layer
                WHERE stock_move_id = sm.id
                ORDER BY id
                LIMIT 1
            ) svl_keep ON TRUE
            WHERE sm.state = 'done'
              AND sm.company_id = %s
              AND sp.date_done >= %s
              AND sp.date_done <= %s
              AND (
                SELECT count(*)
                FROM account_move am
                WHERE am.stock_move_id = sm.id
                  AND am.type = 'entry'
                  AND am.state = 'posted'
              ) = 2
              AND (
                SELECT count(*)
                FROM stock_valuation_layer svl
                WHERE svl.stock_move_id = sm.id
              ) = 2
              AND abs(am_keep.amount_total - am_remove.amount_total) <= %s
              AND abs(abs(svl_keep.value) - abs(svl_remove.value)) <= %s
            ORDER BY sp.name, sm.id
            """,
            (company_id, date_from, date_to, amount_tolerance, amount_tolerance),
        )
        rows = []
        for row in self.env.cr.dictfetchall():
            rows.append({
                'picking_id': row['picking_id'],
                'picking_name': row['picking_name'],
                'stock_move_id': row['move_id'],
                'product_id': row['product_id'],
                'keep_move_id': row['keep_am_id'],
                'keep_move_name': row['keep_am_name'],
                'remove_move_id': row['remove_am_id'],
                'remove_move_name': row['remove_am_name'],
                'remove_svl_id': row['remove_svl_id'],
                'duplicate_amount': row['duplicate_amount'],
            })
        return rows

    @api.model
    def cancel_duplicate_entry(self, remove_move_id, remove_svl_id=None):
        """Cancel one duplicate stock journal (keep the move on file, state=cancel)."""
        move = self.env['account.move'].browse(remove_move_id).exists()
        if not move:
            raise UserError(_('Journal entry %s no longer exists.') % remove_move_id)
        if move.state == 'cancel':
            return True
        if move.state == 'posted':
            move.button_draft()
        if move.state == 'draft':
            move.button_cancel()
        if move.state != 'cancel':
            raise UserError(
                _('Could not cancel journal entry %s (state: %s).')
                % (move.display_name, move.state)
            )
        return True

    @api.model
    def remove_duplicate_entry(self, remove_move_id, remove_svl_id=None):
        """Backward-compatible alias for cancel-only cleanup."""
        return self.cancel_duplicate_entry(remove_move_id, remove_svl_id)
