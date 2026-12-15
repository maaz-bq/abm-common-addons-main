# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import base64
import csv
import io

from odoo import api, fields, models, _


class VatSyncFailureLine(models.Model):
    _name = 'vat.sync.failure.line'
    _description = 'VAT Sync Failure Report Line'
    _order = 'id desc'

    drain_run_id = fields.Many2one('vat.sync.drain.run', string='Drain Run', ondelete='cascade', index=True)
    gate_id = fields.Many2one('vat.sync.gate', string='Gate', ondelete='set null')
    state_id = fields.Many2one('vat.sync.state', string='State Row', ondelete='set null')
    identifier = fields.Char(string='Identifier')
    identifier_type = fields.Char(string='Identifier Type')
    res_model = fields.Char(string='Model')
    res_id = fields.Integer(string='Res ID')
    display_name = fields.Char(string='Display Name')
    target = fields.Char(string='Target')
    error_code = fields.Char(string='Error Code', index=True)
    rule = fields.Char(string='Rule')
    reason = fields.Text(string='Reason')
    field_name = fields.Char(string='Field')
    dependencies = fields.Text(string='Dependencies')
    dependency_root = fields.Char(string='Dependency Root')
    chunk_index = fields.Integer(string='Chunk Index')
    row_index = fields.Integer(string='Row Index')
    api_request_id = fields.Char(string='API Request ID')
    gate_status = fields.Char(string='Gate Status')
    sent_to_email = fields.Selection([('yes', 'Yes'), ('no', 'No')], default='no')
    email_recipients = fields.Char(string='Email Recipients')
    occurred_at = fields.Datetime(string='Occurred At', default=fields.Datetime.now)

    @api.model
    def log_from_state(self, state, error_code, reason, drain_run=None, gate=None, **extra):
        vals = {
            'drain_run_id': drain_run.id if drain_run else False,
            'gate_id': gate.id if gate else False,
            'state_id': state.id if state else False,
            'identifier': extra.get('identifier') or state.doc_key or state.record_name,
            'identifier_type': extra.get('identifier_type') or state.target,
            'res_model': state.res_model,
            'res_id': state.res_id,
            'display_name': state.record_name,
            'target': state.target,
            'error_code': error_code,
            'rule': extra.get('rule') or '',
            'reason': reason,
            'field_name': extra.get('field') or '',
            'dependencies': extra.get('dependencies') or '',
            'dependency_root': extra.get('dependency_root') or '',
            'chunk_index': extra.get('chunk_index') or 0,
            'row_index': extra.get('row_index') or 0,
            'api_request_id': extra.get('api_request_id') or '',
            'gate_status': gate.status if gate else '',
        }
        return self.create(vals)

    @api.model
    def export_csv_attachment(self, lines):
        """Return (filename, base64 content) for download."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            'identifier', 'identifier_type', 'model', 'res_id', 'display_name', 'target',
            'error_code', 'rule', 'reason', 'field', 'dependencies', 'dependency_root',
            'chunk_index', 'row_index', 'api_request_id', 'gate_status',
            'sent_to_email', 'email_recipients', 'occurred_at',
        ])
        for line in lines:
            writer.writerow([
                line.identifier or '',
                line.identifier_type or '',
                line.res_model or '',
                line.res_id or '',
                line.display_name or '',
                line.target or '',
                line.error_code or '',
                line.rule or '',
                (line.reason or '').replace('\n', ' ')[:500],
                line.field_name or '',
                line.dependencies or '',
                line.dependency_root or '',
                line.chunk_index or '',
                line.row_index or '',
                line.api_request_id or '',
                line.gate_status or '',
                line.sent_to_email or 'no',
                line.email_recipients or '',
                line.occurred_at or '',
            ])
        content = base64.b64encode(output.getvalue().encode('utf-8'))
        return 'vat_sync_failure_report.csv', content
