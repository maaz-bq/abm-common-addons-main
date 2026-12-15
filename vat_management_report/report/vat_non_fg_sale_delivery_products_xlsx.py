# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatNonFgSaleDeliveryProductsXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_non_fg_delivery_products_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.sale.syncstate.report.xlsx.base']
    _description = 'Non-FG products on sale deliveries XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.non.fg.sale.delivery.products.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        self._sheet_overview(workbook, fmts, payload)
        self._sheet_products(workbook, fmts, payload)
        self._sheet_delivery_lines(workbook, fmts, payload)

    def _sheet_overview(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Overview')
        sheet.set_column(0, 0, 36)
        sheet.set_column(1, 1, 40)
        sheet.merge_range(
            0, 0, 0, 1,
            _('Non-FG products on sale deliveries'),
            fmts['title'],
        )
        period = '%s — %s' % (data['date_from'], data['date_to'])
        meta = [
            (
                _('Scope'),
                _(
                    'Done outgoing deliveries: products whose template has '
                    'no product tag with VAT finished goods.'
                ),
            ),
            (_('Delivery date (done)'), period),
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
            (_('Distinct products'), ov['product_count']),
            (_('Deliveries with at least one line'), ov['delivery_count']),
            (_('Delivery lines (non-FG)'), ov['delivery_line_count']),
            (_('Total quantity delivered'), ov['total_qty']),
        ]
        for label, value in summary:
            sheet.write(row, 0, label, fmts['label'])
            if isinstance(value, float):
                sheet.write(row, 1, value, fmts['number'])
            else:
                sheet.write(row, 1, value, fmts['text'])
            row += 1

    def _sheet_products(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Products')
        headers = [
            _('Product code'),
            _('Product name'),
            _('Product tags'),
            _('Deliveries'),
            _('Total qty delivered'),
        ]
        widths = [16, 40, 28, 12, 16]
        for idx, width in enumerate(widths):
            sheet.set_column(idx, idx, width)
        sheet.freeze_panes(1, 0)
        rows = []
        for line in data['products']:
            rows.append([
                line['product_code'],
                line['product_name'],
                line['product_tags'],
                line['delivery_count'],
                line['total_qty'],
            ])
        col_formats = (
            [fmts['text']] * 3
            + [fmts['text'], fmts['qty']]
        )
        end_row = self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)
        if rows:
            sheet.write(end_row, 3, _('Total'), fmts['label'])
            sheet.write(end_row, 4, data['overview']['total_qty'], fmts['total'])

    def _sheet_delivery_lines(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Delivery lines')
        headers = [
            _('Delivery (ORDERNO)'),
            _('Delivery date'),
            _('Product code'),
            _('Product name'),
            _('Product tags'),
            _('Quantity'),
            _('API eligible'),
            _('API sent'),
            _('Company'),
        ]
        widths = [18, 18, 14, 32, 24, 12, 10, 10, 18]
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
                line['product_tags'],
                line['quantity'],
                _('Yes') if line['api_eligible'] else _('No'),
                _('Yes') if line['api_sent'] else _('No'),
                line['company_name'],
            ])
        col_formats = (
            [fmts['text']] * 5
            + [fmts['qty']]
            + [fmts['bool']] * 2
            + [fmts['text']]
        )
        self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)