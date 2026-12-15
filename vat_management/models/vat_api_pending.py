# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models

from odoo.addons.vat_management.models.vat_api_http import TARGET_MODELS


class VatApiPending(models.Model):
    _name = 'vat.api.pending'
    _description = 'VAT API Pending Retry'
    _order = 'retry_at, id'

    target_model = fields.Selection(
        selection=list(TARGET_MODELS),
        string='Target Model',
        required=True,
        readonly=True,
    )
    endpoint = fields.Char(string='Endpoint', required=True, readonly=True)
    body = fields.Text(string='Body', required=True, readonly=True)
    idempotency_key = fields.Char(string='Idempotency Key', required=True, readonly=True)
    retry_at = fields.Datetime(string='Retry At', required=True, index=True, readonly=True)
    state = fields.Selection(
        [('waiting', 'Waiting'), ('done', 'Done'), ('failed', 'Failed')],
        string='State',
        default='waiting',
        required=True,
        index=True,
    )
    record_count = fields.Integer(string='Record Count', readonly=True)

    @api.model
    def cron_retry_pending(self):
        """Retry each waiting batch once. A second 429 or 503 is logged and left failed."""
        now = fields.Datetime.now()
        pending = self.sudo().search([
            ('state', '=', 'waiting'),
            ('retry_at', '<=', now),
        ])
        gateway = self.env['vat.api.gateway'].sudo()
        for row in pending:
            gateway.retry_pending(row)
