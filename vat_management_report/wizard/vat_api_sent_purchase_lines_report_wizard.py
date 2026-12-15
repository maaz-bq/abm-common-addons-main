# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""PURCHASEINFO rows already accepted — amounts from ``vat.sync.state`` snapshots."""

from odoo import models


class VatApiSentPurchaseLinesReportWizard(models.TransientModel):
    _name = 'vat.api.sent.purchase.lines.report.wizard'
    _description = 'VAT API Sent Purchase Lines'
    _inherit = 'vat.purchase.syncstate.grain.report.mixin'

    def build_report_payload(self):
        self.ensure_one()
        return self._build_sent_purchase_lines_payload()

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_api_sent_purchase_lines_xlsx',
        ).report_action(self)