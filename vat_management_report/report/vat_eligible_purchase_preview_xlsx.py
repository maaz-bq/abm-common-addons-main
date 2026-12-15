# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatEligiblePurchasePreviewXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_eligible_purchase_preview_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.purchase.report.xlsx.base']
    _description = 'Eligible VAT Purchase Lines preview XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.eligible.purchase.preview.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        self._sheet_overview(workbook, fmts, payload)
        self._write_purchase_line_sheet(
            workbook, fmts, 'Eligible lines', payload['details'], payload['overview'],
        )
        self._write_purchase_need_correction_sheet(
            workbook,
            fmts,
            payload.get('need_correction') or [],
            payload.get('need_correction_overview')
            or payload['overview'],
        )

    def _sheet_overview(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Overview')
        sheet.set_column(0, 0, 28)
        sheet.set_column(1, 1, 48)
        sheet.merge_range(
            0, 0, 0, 1,
            _('Eligible Purchase Lines (PURCHASEINFO preview)'),
            fmts['title'],
        )
        period = '%s — %s' % (data['date_from'], data['date_to'])
        meta = [
            (_('Scope'), _(
                'Done incoming purchase receipts with VAT API eligible = True '
                '(returns excluded)'
            )),
            (_('Receive date (done)'), period),
            (_('Company'), data['company_name']),
            (_('Generated at'), data['generated_at']),
        ]
        row = 2
        for label, value in meta:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(row, 1, value, fmts['text'])
            row += 1
        row += 1
        ov = data['overview']
        summary = [
            (_('PURCHASEINFO-shaped rows'), ov['row_count']),
            (_('Receipts'), ov['receipt_count']),
            (_('Product codes'), ov['product_count']),
            (_('Total quantity'), ov['total_qty']),
            (_('Total amount (unit price)'), ov['total_amount']),
            (_('Rows needing correction'), data.get('need_correction_overview', {}).get(
                'row_count', 0,
            )),
        ]
        for label, value in summary:
            sheet.write(row, 0, label, fmts['label'])
            if isinstance(value, float):
                sheet.write(row, 1, value, fmts['number'])
            else:
                sheet.write(row, 1, value, fmts['text'])
            row += 1
