# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models

from odoo.addons.vat_management.models.vat_api_http import TARGET_MODELS


class VatApiSentCode(models.Model):
    _name = 'vat.api.sent.code'
    _description = 'VAT API Sent Code'
    _order = 'id desc'
    _rec_name = 'code'

    target_model = fields.Selection(
        selection=list(TARGET_MODELS),
        string='Target Model',
        required=True,
        index=True,
        readonly=True,
    )
    code = fields.Char(string='Code', required=True, index=True, readonly=True)

    _sql_constraints = [
        (
            'vat_api_sent_code_uniq',
            'unique(target_model, code)',
            'This code is already recorded for that target.',
        ),
    ]

    def mark_codes(self, target_model, codes):
        """Remember codes the VAT API has accepted or already stores. Comparison is case-insensitive."""
        for raw in codes:
            normalized = (raw or '').strip().upper()
            if not normalized:
                continue
            existing = self.search([
                ('target_model', '=', target_model),
                ('code', '=', normalized),
            ], limit=1)
            if not existing:
                self.create({
                    'target_model': target_model,
                    'code': normalized,
                })
