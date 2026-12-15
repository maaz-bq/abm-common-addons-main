# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatEligibilityReconcileXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_eligibility_reconcile_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.sale.syncstate.report.xlsx.base']
    _description = 'VAT eligibility reconcile XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.eligibility.reconcile.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        eligible_preview = self.env[
            'report.vat_management_report.vat_eligible_sale_preview_xlsx'
        ]
        eligible_preview._sheet_detail(workbook, fmts, payload['eligible'])
        self._sheet_pool_lines(workbook, fmts, payload)
        self._sheet_comparison(workbook, fmts, payload)

    def _sheet_pool_lines(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('All FG delivery lines')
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
        pool = data['pool']
        rows = []
        for line in pool['details']:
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
            sheet.write(end_row, 4, pool['overview']['total_qty'], fmts['total'])
            sheet.write(end_row, 7, pool['overview']['total_amount'], fmts['total'])

    def _sheet_comparison(self, workbook, fmts, data):
        sheet = workbook.add_worksheet('Overview comparison')
        sheet.set_column(0, 0, 42)
        sheet.set_column(1, 1, 22)
        sheet.merge_range(
            0, 0, 0, 1,
            _('VAT FG Pool vs Marked Eligible — overview'),
            fmts['title'],
        )
        period = '%s — %s' % (data['date_from'], data['date_to'])
        meta = [
            (_('Delivery date (done)'), period),
            (_('Company'), data['company_name']),
            (_('Generated at'), data['generated_at']),
            (
                _('FG pool'),
                _(
                    'Done outgoing deliveries with FG qty in the period '
                    '(eligible or not).'
                ),
            ),
            (
                _('Eligible only'),
                _(
                    'Outgoing deliveries marked API eligible, with one row '
                    'per product line.'
                ),
            ),
        ]
        row = 2
        for label, value in meta:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(row, 1, value, fmts['text'])
            row += 1
        row += 1

        pool = data['comparison']['pool']
        eligible = data['comparison']['eligible']

        def write_block(title, overview):
            nonlocal row
            sheet.write(row, 0, title, fmts['subtitle'])
            row += 1
            metrics = [
                (_('Total sales deliveries'), overview['delivery_count']),
                (_('Total products'), overview['product_count']),
                (_('Total quantity'), overview['total_qty']),
                (_('Total amount (list price)'), overview['total_amount']),
            ]
            for label, value in metrics:
                sheet.write(row, 0, label, fmts['label'])
                if isinstance(value, float):
                    sheet.write(row, 1, value, fmts['number'])
                else:
                    sheet.write(row, 1, value, fmts['text'])
                row += 1
            row += 1

        write_block(
            _('All sales deliveries (marked or not marked)'),
            pool,
        )
        write_block(
            _('All sales deliveries (only marked API eligible)'),
            eligible,
        )

        if pool['total_amount']:
            share = (eligible['total_amount'] / pool['total_amount']) * 100.0
        else:
            share = 0.0
        sheet.write(row, 0, _('Eligible amount / FG pool %'), fmts['label'])
        sheet.write(row, 1, share, fmts['number'])