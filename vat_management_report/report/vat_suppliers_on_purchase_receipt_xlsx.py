# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatSuppliersOnPurchaseReceiptXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_suppliers_po_receipt_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.sale.syncstate.report.xlsx.base']
    _description = 'Suppliers on purchase receipts XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.suppliers.on.purchase.receipt.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        sheet = workbook.add_worksheet('Suppliers')
        headers = [
            _('Supplier'), _('Ref'), _('Partner status'), _('Supplier sync OK'),
            _('Receipt'), _('Receive date'), _('PO'),
            _('Receipt eligible'), _('Receipt sent'), _('Company'),
        ]
        for idx, width in enumerate([28, 12, 14, 14, 18, 18, 14, 12, 12, 18]):
            sheet.set_column(idx, idx, width)
        rows = [[
            line['partner_name'], line['partner_ref'], line['partner_state'],
            _('Yes') if line['supplier_sync_ok'] else _('No'),
            line['receipt_name'], line['receive_date'], line['pono'],
            _('Yes') if line['api_eligible'] else _('No'),
            _('Yes') if line['api_sent'] else _('No'),
            line['company_name'],
        ] for line in payload['details']]
        self._write_table(
            sheet, 0, 0, headers, rows, fmts,
            [fmts['text']] * 3 + [fmts['bool']] + [fmts['text']] * 3
            + [fmts['bool']] * 2 + [fmts['text']],
        )
        ov = workbook.add_worksheet('Overview')
        ov.set_column(0, 0, 28)
        ov.set_column(1, 1, 40)
        ov.merge_range(0, 0, 0, 1, _('Suppliers on purchase receipts'), fmts['title'])
        row = 2
        for label, value in [
            (_('Period'), '%s — %s' % (payload['date_from'], payload['date_to'])),
            (_('Company'), payload['company_name']),
            (_('Generated at'), payload['generated_at']),
            (_('Supplier rows'), payload['overview']['row_count']),
            (_('Distinct suppliers'), payload['overview']['supplier_count']),
            (_('Receipts'), payload['overview']['receipt_count']),
            (_('Eligible receipts'), payload['overview']['eligible_receipt_count']),
            (_('Sent receipts'), payload['overview']['sent_receipt_count']),
        ]:
            ov.write(row, 0, label, fmts['label'])
            ov.write(row, 1, value, fmts['text'])
            row += 1
