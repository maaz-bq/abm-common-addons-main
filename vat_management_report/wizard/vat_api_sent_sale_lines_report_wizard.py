# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models


class VatApiSentSaleLinesReportWizard(models.TransientModel):
    _name = 'vat.api.sent.sale.lines.report.wizard'
    _description = 'VAT API Sent Sale Lines'
    _inherit = 'vat.sale.syncstate.grain.report.mixin'

    def build_report_payload(self):
        self.ensure_one()
        return self._build_sent_sale_lines_payload()

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_api_sent_sale_lines_xlsx',
        ).report_action(self)
