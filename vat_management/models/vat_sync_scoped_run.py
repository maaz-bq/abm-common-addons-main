# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.vat_management.models.vat_sync_scope import SCOPED_SEND_STEPS

VAT_SYNC_SCOPED_CHANNEL = 'vat_sync_scoped_test'


class VatSyncScopedRun(models.Model):
    _name = 'vat.sync.scoped.run'
    _description = 'VAT scoped test send from deliveries'
    _order = 'id desc'

    name = fields.Char(string='Reference', readonly=True, copy=False, default='/')
    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('running', 'Running'),
            ('done', 'Done'),
            ('failed', 'Failed'),
        ],
        default='pending',
        readonly=True,
    )
    picking_ids = fields.Many2many(
        'stock.picking',
        string='Deliveries',
        readonly=True,
    )
    unit_count = fields.Integer(readonly=True, default=0)
    customer_count = fields.Integer(readonly=True, default=0)
    product_count = fields.Integer(readonly=True, default=0)
    sale_line_count = fields.Integer(readonly=True, default=0)
    result_message = fields.Text(string='Result', readonly=True)

    @api.model
    def create(self, vals):
        record = super(VatSyncScopedRun, self).create(vals)
        record.sudo().write({'name': _('VAT scoped send #%s') % record.id})
        return record

    @api.model
    def enqueue_from_pickings(self, pickings):
        closure = self.env['vat.sync.scope'].closure_from_pickings(pickings)
        summary = self.env['vat.sync.scope'].summarize_closure(closure)
        run = self.create({
            'picking_ids': [(6, 0, closure['picking_ids'])],
            'unit_count': summary['unit_count'],
            'customer_count': summary['customer_count'],
            'product_count': summary['product_count'],
            'sale_line_count': summary['sale_line_count'],
        })
        run.with_delay(
            channel=VAT_SYNC_SCOPED_CHANNEL,
            description=_('VAT scoped test send #%s') % run.id,
        )._job_scoped_send(closure)
        return run

    def _job_scoped_send(self, closure):
        for run in self:
            run._execute_scoped_send(closure)

    def _execute_scoped_send(self, closure):
        self.ensure_one()
        run = self.sudo()
        run.write({'state': 'running'})
        wizard = self.env['vat.data.send.wizard'].sudo()
        gateway = self.env['vat.api.gateway'].sudo()
        State = self.env['vat.sync.state'].sudo()
        lines = []
        try:
            for target, res_model in SCOPED_SEND_STEPS:
                record_ids = closure.get(res_model) or []
                if not record_ids:
                    continue
                rows = wizard._prepare_rows_for_scoped(target, res_model, record_ids)
                if not rows:
                    continue
                counts = gateway.send_rows(target, rows, wait=True)
                if counts['succeeded']:
                    State.upsert_scoped_records(
                        target, res_model, record_ids, mark_sent_ok=True,
                    )
                lines.append(_(
                    '%s: %d row(s), sent %d, succeeded %d, failed %d.'
                ) % (
                    target,
                    len(rows),
                    counts['sent'],
                    counts['succeeded'],
                    counts['failed'],
                ))
                if counts.get('halt_reason'):
                    raise UserError(counts['halt_reason'])
                if counts['failed'] and not counts['succeeded']:
                    raise UserError(_(
                        'Scoped send stopped at target "%s" (no successful rows).'
                    ) % target)
            run.write({
                'state': 'done',
                'result_message': '\n'.join(lines) if lines else _('Nothing to send.'),
            })
        except Exception as exc:
            run.write({
                'state': 'failed',
                'result_message': '%s\n%s' % (
                    '\n'.join(lines),
                    exc,
                ) if lines else str(exc),
            })
            raise
