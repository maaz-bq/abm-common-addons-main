# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatApiSentSaleLinesXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_api_sent_sale_lines_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.sale.syncstate.report.xlsx.base']
    _description = 'VAT API Sent Sale Lines XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.api.sent.sale.lines.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        self._sheet_overview_sent(workbook, fmts, payload)
        self._sheet_detail(workbook, fmts, payload)

    def _sheet_overview_sent(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Overview')
        sheet.set_column(0, 0, 28)
        sheet.set_column(1, 1, 40)
        sheet.merge_range(
            0, 0, 0, 1,
            _('VAT API Sent Sale Lines'),
            fmts['title'],
        )
        period = '%s — %s' % (data['date_from'], data['date_to'])
        meta = [
            (_('Scope'), _('Done outgoing deliveries with VAT API sent = True')),
            (_('Delivery date (done)'), period),
            (_('Company'), data['company_name']),
            (_('Generated at'), data['generated_at']),
            (_('Amounts'), _(
                'Quantity, unit price, and subtotal from vat.sync.state'
            )),
        ]
        row = 2
        for label, value in meta:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(row, 1, value, fmts['text'])
            row += 1
        row += 1
        ov = data['overview']
        summary = [
            (_('SALESINFO-shaped rows'), ov['row_count']),
            (_('Deliveries'), ov['delivery_count']),
            (_('Product codes'), ov['product_count']),
            (_('Total quantity'), ov['total_qty']),
            (_('Total amount (sent)'), ov['total_amount']),
        ]
        for label, value in summary:
            sheet.write(row, 0, label, fmts['label'])
            if isinstance(value, float):
                sheet.write(row, 1, value, fmts['number'])
            else:
                sheet.write(row, 1, value, fmts['text'])
            row += 1

    def _sheet_detail(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Sent lines')
        headers = [
            _('Delivery (ORDERNO)'),
            _('Delivery date'),
            _('Product code'),
            _('Product name'),
            _('Quantity'),
            _('Sale price'),
            _('VAT rate %'),
            _('Subtotal'),
            _('API eligible'),
            _('API sent'),
            _('Customer'),
            _('Customer type'),
            _('Company'),
        ]
        widths = [18, 18, 14, 32, 12, 12, 10, 14, 10, 10, 22, 14, 18]
        for idx, width in enumerate(widths):
            sheet.set_column(idx, idx, width)
        sheet.freeze_panes(1, 0)
        rows = []
        for line in data['details']:
            rows.append([
                line['orderno'],
                line['delivery_date'],
                line['product_code'],
                line['product_name'],
                line['quantity'],
                line['list_price'],
                line['vat_rate'],
                line['total'],
                _('Yes') if line['api_eligible'] else _('No'),
                _('Yes') if line['api_sent'] else _('No'),
                line['partner_name'],
                line['mobile_customer_type'],
                line['company_name'],
            ])
        col_formats = (
            [fmts['text']] * 4
            + [fmts['qty'], fmts['number'], fmts['number'], fmts['number']]
            + [fmts['bool']] * 2
            + [fmts['text']] * 3
        )
        end_row = self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)
        if rows:
            sheet.write(end_row, 3, _('Total'), fmts['label'])
            sheet.write(end_row, 4, data['overview']['total_qty'], fmts['total'])
            sheet.write(end_row, 7, data['overview']['total_amount'], fmts['total'])
