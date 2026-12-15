# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models

from odoo.addons.vat_management.models.vat_api_http import TARGET_MODELS


class VatApiLog(models.Model):
    _name = 'vat.api.log'
    _description = 'VAT API Log'
    _order = 'id desc'

    user_id = fields.Many2one('res.users', string='User', readonly=True, default=lambda self: self.env.user)
    target_model = fields.Selection(
        selection=list(TARGET_MODELS),
        string='Target Model',
        readonly=True,
    )
    endpoint = fields.Char(string='Endpoint', readonly=True)
    record_count = fields.Integer(string='Record Count', readonly=True)
    http_status = fields.Integer(string='HTTP Status', readonly=True)
    success = fields.Boolean(string='Success', readonly=True)
    response_text = fields.Text(string='Response Text', readonly=True)
    error_message = fields.Text(string='Error Message', readonly=True)
    request_preview = fields.Text(string='Request Preview', readonly=True)
    sync_operation_id = fields.Char(string='Sync Operation ID', readonly=True, index=True)
