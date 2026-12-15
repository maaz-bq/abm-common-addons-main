# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _


class VatPurchaseReportXlsxBase(models.AbstractModel):
    _name = 'vat.purchase.report.xlsx.base'
    _inherit = 'vat.sale.syncstate.report.xlsx.base'
    _description = 'Shared XLSX helpers for purchase VAT reports'

    def _write_purchase_line_sheet(self, workbook, fmts, sheet_name, details, overview):
        sheet = workbook.add_worksheet(sheet_name)
        headers = [
            _('Receipt (CHALLAN_BENO)'),
            _('Receive date'),
            _('PO'),
            _('Product code'),
            _('Product name'),
            _('Quantity'),
            _('Unit price'),
            _('VAT rate %'),
            _('Subtotal'),
            _('AMTEXAMVAT'),
            _('VAT_AMT'),
            _('FG'),
            _('API eligible'),
            _('API sent'),
            _('Supplier'),
            _('Company'),
        ]
        widths = [18, 18, 14, 14, 28, 12, 12, 10, 14, 12, 12, 8, 10, 10, 22, 18]
        for idx, width in enumerate(widths):
            sheet.set_column(idx, idx, width)
        sheet.freeze_panes(1, 0)
        rows = []
        for line in details:
            rows.append([
                line['challan_beno'],
                line['receive_date'],
                line.get('pono', ''),
                line['product_code'],
                line['product_name'],
                line['quantity'],
                line['unit_price'],
                line['vat_rate'],
                line['total'],
                line.get('amtexamvat', 0.0),
                line.get('vat_amt', 0.0),
                _('Yes') if line.get('is_fg', True) else _('No'),
                _('Yes') if line['api_eligible'] else _('No'),
                _('Yes') if line['api_sent'] else _('No'),
                line['partner_name'],
                line['company_name'],
            ])
        col_formats = (
            [fmts['text']] * 5
            + [fmts['qty'], fmts['number'], fmts['number'], fmts['number'],
               fmts['number'], fmts['number']]
            + [fmts['bool']] * 3
            + [fmts['text']] * 2
        )
        end_row = self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)
        if rows:
            sheet.write(end_row, 4, _('Total'), fmts['label'])
            sheet.write(end_row, 5, overview['total_qty'], fmts['total'])
            sheet.write(end_row, 8, overview['total_amount'], fmts['total'])

    def _write_purchase_need_correction_sheet(self, workbook, fmts, details, overview):
        sheet = workbook.add_worksheet('need correction')
        headers = [
            _('Receipt (CHALLAN_BENO)'),
            _('Receive date'),
            _('PO'),
            _('Product code'),
            _('Product name'),
            _('Vendor tax'),
            _('Quantity'),
            _('Unit price'),
            _('VAT rate %'),
            _('Subtotal'),
            _('AMTEXAMVAT'),
            _('ATV_VALUE'),
            _('VAT_AMT'),
            _('SD_VALUE'),
            _('AIT_VALUE'),
            _('CD_VALUE'),
            _('RD_VALUE'),
            _('CFDUTIES'),
            _('FG'),
            _('Supplier'),
            _('Supplier approve state'),
            _('Issues'),
        ]
        widths = (
            [18, 18, 14, 14, 28, 22, 12, 12, 10, 14]
            + [12] * 8
            + [8, 22, 16, 48]
        )
        for idx, width in enumerate(widths):
            sheet.set_column(idx, idx, width)
        sheet.freeze_panes(1, 0)
        rows = []
        for line in details:
            issues = line.get('correction_issues') or []
            rows.append([
                line['challan_beno'],
                line['receive_date'],
                line.get('pono', ''),
                line['product_code'],
                line['product_name'],
                line.get('vendor_tax', ''),
                line['quantity'],
                line['unit_price'],
                line['vat_rate'],
                line['total'],
                line.get('amtexamvat', 0.0),
                line.get('atv_value', 0.0),
                line.get('vat_amt', 0.0),
                line.get('sd_value', 0.0),
                line.get('ait_value', 0.0),
                line.get('cd_value', 0.0),
                line.get('rd_value', 0.0),
                line.get('cfduties', 0.0),
                _('Yes') if line.get('is_fg', True) else _('No'),
                line['partner_name'],
                line.get('partner_state', ''),
                '; '.join(issues),
            ])
        col_formats = (
            [fmts['text']] * 6
            + [fmts['qty'], fmts['number'], fmts['number'], fmts['number']]
            + [fmts['number']] * 8
            + [fmts['bool']]
            + [fmts['text']] * 2
            + [fmts['text']]
        )
        end_row = self._write_table(sheet, 0, 0, headers, rows, fmts, col_formats)
        if rows:
            sheet.write(end_row, 4, _('Total'), fmts['label'])
            sheet.write(end_row, 6, overview['total_qty'], fmts['total'])
            sheet.write(end_row, 9, overview['total_amount'], fmts['total'])
