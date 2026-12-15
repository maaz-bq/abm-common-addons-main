# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatSalesSentReportXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_sales_sent_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'VAT Sales Sent XLSX Report'

    def _formats(self, workbook):
        return {
            'title': workbook.add_format({
                'font_size': 14, 'bold': True, 'align': 'center', 'valign': 'vcenter',
                'border': 1,
            }),
            'subtitle': workbook.add_format({
                'font_size': 11, 'align': 'left', 'valign': 'vcenter', 'border': 1,
            }),
            'header': workbook.add_format({
                'font_size': 10, 'bold': True, 'align': 'center', 'valign': 'vcenter',
                'border': 1, 'bg_color': '#D9E1F2', 'text_wrap': True,
            }),
            'text': workbook.add_format({
                'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'border': 1,
            }),
            'number': workbook.add_format({
                'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'border': 1,
                'num_format': '#,##0.00',
            }),
            'int': workbook.add_format({
                'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'border': 1,
                'num_format': '#,##0',
            }),
            'label': workbook.add_format({
                'font_size': 10, 'bold': True, 'align': 'left', 'valign': 'vcenter',
                'border': 1, 'bg_color': '#F2F2F2',
            }),
            'total': workbook.add_format({
                'font_size': 10, 'bold': True, 'align': 'right', 'valign': 'vcenter',
                'border': 1, 'bg_color': '#FFF2CC', 'num_format': '#,##0.00',
            }),
            'total_int': workbook.add_format({
                'font_size': 10, 'bold': True, 'align': 'right', 'valign': 'vcenter',
                'border': 1, 'bg_color': '#FFF2CC', 'num_format': '#,##0',
            }),
        }

    def _write_table(
        self, sheet, row, col, headers, rows, fmts, col_formats=None,
    ):
        col_formats = col_formats or [fmts['text']] * len(headers)
        for idx, header in enumerate(headers):
            sheet.write(row, col + idx, header, fmts['header'])
        row += 1
        for line in rows:
            for idx, value in enumerate(line):
                fmt = col_formats[idx] if idx < len(col_formats) else fmts['text']
                sheet.write(row, col + idx, value, fmt)
            row += 1
        return row

    def _sheet_overview(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Overview')
        sheet.set_column(0, 0, 28)
        sheet.set_column(1, 1, 40)
        ov = data['overview']
        title = _('VAT Sales Sent Report')
        period = '%s — %s' % (data['date_from'], data['date_to'])
        sheet.merge_range(0, 0, 0, 1, title, fmts['title'])
        meta = [
            (_('Period'), period),
            (_('Date filter'), data['date_basis']),
            (_('Company'), data['company_name']),
            (_('Customer filter'), data['customer_filter']),
            (_('Generated at'), data['generated_at']),
        ]
        row = 2
        for label, value in meta:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(row, 1, value, fmts['text'])
            row += 1
        row += 1
        sheet.write(row, 0, _('Summary'), fmts['title'])
        row += 1
        summary = [
            (_('SALESINFO lines sent'), ov['sales_line_count']),
            (_('Deliveries'), ov['delivery_count']),
            (_('Distinct products'), ov['product_count']),
            (_('Distinct customers'), ov['customer_count']),
            (_('Total quantity (VAT)'), ov['total_qty']),
            (_('Total sale value (qty × list price sent)'), ov['total_value']),
            (_('Lines skipped (mapping error)'), ov['skipped_line_count']),
        ]
        for label, value in summary:
            sheet.write(row, 0, label, fmts['label'])
            if isinstance(value, float):
                sheet.write(row, 1, value, fmts['number'])
            else:
                sheet.write(row, 1, value, fmts['int'] if isinstance(value, int) else fmts['text'])
            row += 1

    def _sheet_details(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Details')
        headers = [
            _('Sent at'),
            _('Sent date'),
            _('SALESINFO ID'),
            _('Delivery'),
            _('Delivery date'),
            _('Customer code'),
            _('Customer'),
            _('Product code'),
            _('Product'),
            _('Qty'),
            _('Unit price (VAT)'),
            _('Line value'),
            _('VAT rate %'),
            _('Invoice'),
            _('Sale order'),
        ]
        widths = [18, 12, 12, 16, 12, 14, 28, 14, 30, 10, 14, 14, 10, 16, 16]
        for idx, width in enumerate(widths):
            sheet.set_column(idx, idx, width)
        sheet.freeze_panes(1, 0)
        rows = []
        for line in data['details']:
            rows.append([
                line['sent_at'],
                line['sent_date'],
                line['salesinfo_id'],
                line['delivery_no'],
                line['delivery_date'],
                line['customer_code'],
                line['customer_name'],
                line['product_code'],
                line['product_name'],
                line['qty'],
                line['unit_price'],
                line['line_value'],
                line['vat_rate'],
                line['invoice'],
                line['sale_order'],
            ])
        col_formats = (
            [fmts['text']] * 9
            + [fmts['number'], fmts['number'], fmts['number'], fmts['number']]
            + [fmts['text'], fmts['text']]
        )
        end_row = self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)
        if rows:
            sheet.write(end_row, 8, _('Total'), fmts['label'])
            sheet.write(end_row, 9, data['overview']['total_qty'], fmts['total'])
            sheet.write(end_row, 11, data['overview']['total_value'], fmts['total'])

    def _sheet_by_product(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('By Product')
        headers = [
            _('Product code'),
            _('Product'),
            _('Lines'),
            _('Qty'),
            _('Sale value'),
        ]
        sheet.set_column(0, 1, 16)
        sheet.set_column(2, 4, 14)
        rows = [
            [
                item['product_code'],
                item['product_name'],
                item['line_count'],
                item['qty'],
                item['value'],
            ]
            for item in data['by_product']
        ]
        col_formats = [fmts['text'], fmts['text'], fmts['int'], fmts['number'], fmts['number']]
        end_row = self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)
        if rows:
            sheet.write(end_row, 1, _('Total'), fmts['label'])
            sheet.write(end_row, 2, sum(r[2] for r in rows), fmts['total_int'])
            sheet.write(end_row, 3, data['overview']['total_qty'], fmts['total'])
            sheet.write(end_row, 4, data['overview']['total_value'], fmts['total'])

    def _sheet_by_customer(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('By Customer')
        headers = [
            _('Customer code'),
            _('Customer'),
            _('Deliveries'),
            _('Lines'),
            _('Qty'),
            _('Sale value'),
        ]
        sheet.set_column(0, 1, 16)
        sheet.set_column(2, 5, 14)
        rows = [
            [
                item['customer_code'],
                item['customer_name'],
                item['delivery_count'],
                item['line_count'],
                item['qty'],
                item['value'],
            ]
            for item in data['by_customer']
        ]
        col_formats = (
            [fmts['text'], fmts['text'], fmts['int'], fmts['int'], fmts['number'], fmts['number']]
        )
        self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)

    def _sheet_by_delivery(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('By Delivery')
        headers = [
            _('Delivery'),
            _('Delivery date'),
            _('Customer code'),
            _('Customer'),
            _('Lines'),
            _('Qty'),
            _('Sale value'),
        ]
        sheet.set_column(0, 3, 16)
        sheet.set_column(4, 6, 12)
        rows = [
            [
                item['delivery_no'],
                item['delivery_date'],
                item['customer_code'],
                item['customer_name'],
                item['line_count'],
                item['qty'],
                item['value'],
            ]
            for item in data['by_delivery']
        ]
        col_formats = (
            [fmts['text']] * 4 + [fmts['int'], fmts['number'], fmts['number']]
        )
        self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)

    def _sheet_by_month(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('By Month')
        headers = [
            _('Month'),
            _('Monthly cap %'),
            _('Daily cap %'),
            _('FG deliveries'),
            _('Sent deliveries'),
            _('Eligible deliveries'),
            _('Products (sent)'),
            _('Sent qty'),
            _('Sent amount (list price)'),
            _('Avg list price'),
            _('FG pool amount'),
            _('Eligible amount'),
            _('Eligible / FG pool %'),
            _('Headroom vs monthly cap'),
        ]
        col_formats = [
            fmts['text'],
            fmts['number'],
            fmts['number'],
            fmts['int'],
            fmts['int'],
            fmts['int'],
            fmts['int'],
            fmts['number'],
            fmts['number'],
            fmts['number'],
            fmts['number'],
            fmts['number'],
            fmts['number'],
            fmts['number'],
        ]
        sheet.set_column(0, 0, 14)
        sheet.set_column(1, 13, 16)
        rows = []
        for item in data.get('by_month') or []:
            rows.append([
                item['month_label'],
                item['monthly_cap_percent'],
                item['daily_cap_percent'],
                item['fg_delivery_count'],
                item['sent_delivery_count'],
                item['eligible_delivery_count'],
                item['product_count'],
                item['sent_qty'],
                item['sent_list_amount'],
                item['avg_list_price'],
                item['fg_pool_amount'],
                item['eligible_amount'],
                item['cap_utilization_percent'],
                item['cap_headroom_percent'],
            ])
        self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)

    def _sheet_errors(self, workbook, fmts, data):
        if not data.get('errors'):
            return
        sheet = workbook.add_worksheet('Skipped Lines')
        headers = [_('Move line ID'), _('Delivery'), _('Product'), _('Reason')]
        sheet.set_column(0, 0, 12)
        sheet.set_column(1, 2, 24)
        sheet.set_column(3, 3, 50)
        rows = [
            [err['move_line_id'], err['delivery'], err['product'], err['error']]
            for err in data['errors']
        ]
        self._write_table(sheet, 0, 0, headers, rows, fmts)

    def _resolve_report_data(self, data, objs):
        """Read filters from the wizard transient record (short URL: docids only)."""
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.sales.sent.report.wizard':
            return wizard._build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        self._sheet_overview(workbook, fmts, payload)
        self._sheet_details(workbook, fmts, payload)
        self._sheet_by_product(workbook, fmts, payload)
        self._sheet_by_customer(workbook, fmts, payload)
        self._sheet_by_delivery(workbook, fmts, payload)
        self._sheet_by_month(workbook, fmts, payload)
        self._sheet_errors(workbook, fmts, payload)
