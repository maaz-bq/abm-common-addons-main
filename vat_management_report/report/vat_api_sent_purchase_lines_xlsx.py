# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatApiSentPurchaseLinesXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_api_sent_purchase_lines_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.purchase.report.xlsx.base']
    _description = 'VAT API Sent Purchase Lines XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.api.sent.purchase.lines.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        sheet = workbook.add_worksheet('Overview')
        sheet.set_column(0, 0, 28)
        sheet.set_column(1, 1, 48)
        sheet.merge_range(0, 0, 0, 1, _('VAT API Sent Purchase Lines'), fmts['title'])
        period = '%s — %s' % (payload['date_from'], payload['date_to'])
        meta = [
            (_('Scope'), _('Done purchase receipts with VAT API sent = True')),
            (_('Receive date (done)'), period),
            (_('Company'), payload['company_name']),
            (_('Generated at'), payload['generated_at']),
        ]
        row = 2
        for label, value in meta:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(row, 1, value, fmts['text'])
            row += 1
        row += 1
        ov = payload['overview']
        for label, value in [
            (_('Rows'), ov['row_count']),
            (_('Receipts'), ov['receipt_count']),
            (_('Product codes'), ov['product_count']),
            (_('Total quantity'), ov['total_qty']),
            (_('Total amount'), ov['total_amount']),
        ]:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(
                row, 1, value,
                fmts['number'] if isinstance(value, float) else fmts['text'],
            )
            row += 1
        details = []
        for line in payload['details']:
            line = dict(line)
            line.setdefault('is_fg', True)
            details.append(line)
        self._write_purchase_line_sheet(
            workbook, fmts, 'Sent lines', details, payload['overview'],
        )
