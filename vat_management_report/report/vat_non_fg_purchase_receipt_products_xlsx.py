# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatNonFgPurchaseReceiptProductsXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_non_fg_po_products_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.sale.syncstate.report.xlsx.base']
    _description = 'Non-FG products on purchase receipts XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.non.fg.purchase.receipt.products.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        products_sheet = workbook.add_worksheet('Products')
        headers = [
            _('Product code'), _('Product name'), _('Tags'), _('Vendor tax'),
            _('Receipt count'), _('Total qty'),
        ]
        for idx, width in enumerate([14, 32, 28, 22, 12, 12]):
            products_sheet.set_column(idx, idx, width)
        rows = [[
            p['product_code'], p['product_name'], p['product_tags'], p.get('vendor_tax', ''),
            p['receipt_count'], p['total_qty'],
        ] for p in payload['products']]
        self._write_table(
            products_sheet, 0, 0, headers, rows, fmts,
            [fmts['text'], fmts['text'], fmts['text'], fmts['text'], fmts['text'], fmts['qty']],
        )
        detail = workbook.add_worksheet('Receipt lines')
        dheaders = [
            _('Receipt'), _('Receive date'), _('Product code'), _('Product name'),
            _('Tags'), _('Vendor tax'), _('Qty'), _('Eligible'), _('Sent'), _('Company'),
        ]
        for idx, width in enumerate([18, 18, 14, 28, 24, 22, 12, 10, 10, 18]):
            detail.set_column(idx, idx, width)
        drows = [[
            line['challan_beno'], line['receive_date'], line['product_code'],
            line['product_name'], line['product_tags'], line.get('vendor_tax', ''),
            line['quantity'],
            _('Yes') if line['api_eligible'] else _('No'),
            _('Yes') if line['api_sent'] else _('No'),
            line['company_name'],
        ] for line in payload['details']]
        self._write_table(
            detail, 0, 0, dheaders, drows, fmts,
            [fmts['text']] * 6 + [fmts['qty']] + [fmts['bool']] * 2 + [fmts['text']],
        )
