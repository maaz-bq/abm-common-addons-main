# -*- coding: utf-8 -*-

import base64
import csv
import io
import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class StockDuplicateValuationCleanupWizard(models.TransientModel):
    _name = 'stock.duplicate.valuation.cleanup.wizard'
    _description = 'Preview and cancel duplicate stock valuation journals'

    date_from = fields.Datetime(
        string='Validated from',
        required=True,
        default=lambda self: fields.Datetime.to_datetime('2026-10-27 00:00:00'),
    )
    date_to = fields.Datetime(
        string='Validated to',
        required=True,
        default=fields.Datetime.now,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('preview', 'Preview'),
        ('done', 'Done'),
    ], default='draft', readonly=True)
    line_ids = fields.One2many(
        'stock.duplicate.valuation.cleanup.line',
        'wizard_id',
        string='Duplicates to cancel',
        readonly=True,
    )
    line_count = fields.Integer(compute='_compute_summary')
    total_duplicate_amount = fields.Monetary(compute='_compute_summary')
    currency_id = fields.Many2one(
        related='company_id.currency_id',
        readonly=True,
    )
    result_message = fields.Text(readonly=True)

    @api.depends('line_ids', 'line_ids.duplicate_amount')
    def _compute_summary(self):
        for wizard in self:
            wizard.line_count = len(wizard.line_ids)
            wizard.total_duplicate_amount = sum(wizard.line_ids.mapped('duplicate_amount'))

    def action_preview(self):
        self.ensure_one()
        service = self.env['stock.duplicate.valuation.cleanup']
        rows = service.find_duplicate_rows(
            self.date_from, self.date_to, self.company_id.id,
        )
        self.line_ids.unlink()
        line_vals = [(0, 0, row) for row in rows]
        self.write({
            'line_ids': line_vals,
            'state': 'preview',
            'result_message': False,
        })
        return self._reopen_wizard()

    def action_cleanup(self):
        self.ensure_one()
        if self.state != 'preview':
            raise UserError(_('Run Preview before approving cleanup.'))
        if not self.line_ids:
            raise UserError(_('Nothing to clean up for the selected period.'))

        # COST_GAP_INSTRUMENT begin
        for line in self.line_ids:
            product = line.stock_move_id.product_id if line.stock_move_id else False
            if not product:
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={remove_move_id=%s, remove_svl_id=%s, stock_move_id=%s} | out={}',
                'before', 'duplicate_valuation_cleanup',
                line.picking_name or '',
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                line.remove_move_id.id, line.remove_svl_id.id,
                line.stock_move_id.id if line.stock_move_id else None,
            )
        # COST_GAP_INSTRUMENT end
        service = self.env['stock.duplicate.valuation.cleanup']
        removed = 0
        errors = []
        for line in self.line_ids:
            try:
                service.cancel_duplicate_entry(
                    line.remove_move_id.id,
                    line.remove_svl_id.id,
                )
                removed += 1
            except UserError as err:
                errors.append('%s: %s' % (line.picking_name or line.stock_move_id.id, err.args[0] if err.args else err))
            except Exception as err:
                errors.append('%s: %s' % (line.picking_name or line.stock_move_id.id, err))

        message = _('Cancelled %d duplicate journal(s).') % removed
        if errors:
            message += '\n\n' + _('Errors:') + '\n' + '\n'.join(errors[:20])
        # COST_GAP_INSTRUMENT begin
        for line in self.line_ids:
            product = line.stock_move_id.product_id if line.stock_move_id else False
            if not product:
                continue
            _logger.info(
                'COST_GAP | phase=%s | op=%s | ref=%s | product=%s | code=%s | '
                'std=%s | other=%s | qty_svl=%s | write_date=%s | '
                'in={remove_move_id=%s, remove_svl_id=%s} | '
                'out={removed_count=%s, std=%s, other=%s}',
                'after', 'duplicate_valuation_cleanup',
                line.picking_name or '',
                product.display_name, product.default_code,
                product.standard_price, product.other_cost, product.quantity_svl,
                product.write_date,
                line.remove_move_id.id, line.remove_svl_id.id,
                removed, product.standard_price, product.other_cost,
            )
        # COST_GAP_INSTRUMENT end
        self.write({
            'state': 'done',
            'result_message': message,
            'line_ids': [(5, 0, 0)],
        })
        return self._reopen_wizard()

    def action_export_csv(self):
        """Download preview lines as CSV (same columns as the wizard list)."""
        self.ensure_one()
        if self.state != 'preview':
            raise UserError(_('Run Preview before downloading the CSV.'))
        if not self.line_ids:
            raise UserError(_('There are no journal entries to export.'))

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow([
            _('Picking'),
            _('Product'),
            _('Keep journal'),
            _('Duplicate journal'),
            _('Amount'),
        ])
        for line in self.line_ids:
            writer.writerow([
                line.picking_name or '',
                line.product_id.display_name or '',
                line.keep_move_name or '',
                line.remove_move_name or '',
                line.duplicate_amount,
            ])

        filename = 'duplicate_valuation_journals_to_cancel_%s.csv' % (
            fields.Datetime.now().strftime('%Y%m%d_%H%M%S')
        )
        attachment = self.env['ir.attachment'].sudo().create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(buffer.getvalue().encode('utf-8-sig')),
            'mimetype': 'text/csv',
            'res_model': self._name,
            'res_id': self.id,
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def _reopen_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Duplicate stock valuation cleanup'),
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }


class StockDuplicateValuationCleanupLine(models.TransientModel):
    _name = 'stock.duplicate.valuation.cleanup.line'
    _description = 'Duplicate stock valuation line to remove'

    wizard_id = fields.Many2one(
        'stock.duplicate.valuation.cleanup.wizard',
        required=True,
        ondelete='cascade',
    )
    picking_id = fields.Many2one('stock.picking', readonly=True)
    picking_name = fields.Char(readonly=True)
    stock_move_id = fields.Many2one('stock.move', readonly=True)
    product_id = fields.Many2one('product.product', readonly=True)
    keep_move_id = fields.Many2one('account.move', readonly=True)
    keep_move_name = fields.Char(readonly=True)
    remove_move_id = fields.Many2one('account.move', readonly=True)
    remove_move_name = fields.Char(readonly=True)
    remove_svl_id = fields.Many2one('stock.valuation.layer', readonly=True)
    duplicate_amount = fields.Monetary(readonly=True)
    currency_id = fields.Many2one(related='wizard_id.currency_id', readonly=True)
