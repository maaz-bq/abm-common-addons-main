# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.vat_management.models.vat_api_http import TARGET_MODELS

VAT_MANUAL_BULK_CHANNEL = 'vat_manual_bulk'


class VatDataSendRun(models.Model):
    _name = 'vat.data.send.run'
    _description = 'VAT manual bulk send run (queue_job, not auto-sync)'
    _order = 'id desc'

    name = fields.Char(string='Reference', readonly=True, copy=False, default='/')
    target_model = fields.Selection(
        selection=list(TARGET_MODELS),
        required=True,
        readonly=True,
    )
    send_limit = fields.Integer(
        string='Records in Chunk',
        readonly=True,
        help='Number of source records in this queue job chunk.',
    )
    chunk_index = fields.Integer(string='Chunk Index', readonly=True, default=0)
    chunk_total = fields.Integer(string='Chunk Total', readonly=True, default=1)
    source_record_ids = fields.Text(
        string='Source Record IDs',
        readonly=True,
        help='Comma-separated Odoo ids for this chunk (stable order).',
    )
    state = fields.Selection(
        selection=[
            ('pending', 'Pending'),
            ('running', 'Running'),
            ('done', 'Done'),
            ('failed', 'Failed'),
        ],
        string='Status',
        default='pending',
        readonly=True,
    )
    result_message = fields.Text(string='Result', readonly=True)

    @api.model
    def create(self, vals):
        record = super(VatDataSendRun, self).create(vals)
        if record.chunk_total > 1 and record.chunk_index:
            name = _('VAT bulk %s #%s (%s/%s)') % (
                record.target_model,
                record.id,
                record.chunk_index,
                record.chunk_total,
            )
        else:
            name = _('VAT bulk %s #%s') % (record.target_model, record.id)
        record.sudo().write({'name': name})
        return record

    def _enqueue_manual_bulk_send(self):
        self.ensure_one()
        self.sudo().write({'state': 'pending'})
        self.with_delay(
            channel=VAT_MANUAL_BULK_CHANNEL,
            description=_('VAT manual bulk send: %s (%s records%s)') % (
                self.target_model,
                self.send_limit,
                ' %s/%s' % (self.chunk_index, self.chunk_total)
                if self.chunk_total > 1 else '',
            ),
            identity_key='vat_manual_bulk:%s' % self.id,
        )._job_run_manual_bulk_send()

    def _job_run_manual_bulk_send(self):
        """queue_job entry point for emergency / manual Send Data wizard only."""
        for run in self:
            run._execute_bulk_send()

    def _execute_bulk_send(self):
        self.ensure_one()
        run = self.sudo()
        run.write({'state': 'running'})
        try:
            wizard = self.env['vat.data.send.wizard'].sudo().create({
                'target_model': run.target_model,
            })
            source_ids = run._parse_source_record_ids()
            result = wizard._run_bulk_send_core(source_ids=source_ids)
            run.write({'state': 'done', 'result_message': result})
        except UserError as err:
            run.write({'state': 'failed', 'result_message': str(err)})
        except Exception as err:
            run.write({
                'state': 'failed',
                'result_message': _('Unexpected error: %s') % err,
            })
            raise

    def _parse_source_record_ids(self):
        self.ensure_one()
        if not self.source_record_ids:
            return []
        return [
            int(part)
            for part in self.source_record_ids.split(',')
            if part.strip()
        ]
