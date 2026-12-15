# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _
from odoo.exceptions import UserError


class VatPurchaseEligibilityReconcileXlsx(models.AbstractModel):
    _name = 'report.vat_management_report.vat_po_elig_reconcile_xlsx'
    _inherit = ['report.report_xlsx.abstract', 'vat.purchase.report.xlsx.base']
    _description = 'VAT purchase eligibility reconcile XLSX'

    def _resolve_report_data(self, data, objs):
        wizard = objs[:1]
        if wizard and wizard._name == 'vat.purchase.eligibility.reconcile.report.wizard':
            return wizard.build_report_payload()
        raise UserError(_(
            'Could not load the report wizard. Close the dialog and download again.'
        ))

    def generate_xlsx_report(self, workbook, data, objs):
        payload = self._resolve_report_data(data, objs)
        fmts = self._formats(workbook)
        self._write_purchase_line_sheet(
            workbook, fmts, 'Eligible lines',
            payload['eligible']['details'], payload['eligible']['overview'],
        )
        self._write_purchase_line_sheet(
            workbook, fmts, 'All receipt lines (pool)',
            payload['pool']['details'], payload['pool']['overview'],
        )
        sheet = workbook.add_worksheet('Overview comparison')
        sheet.set_column(0, 0, 42)
        sheet.set_column(1, 1, 22)
        sheet.merge_range(
            0, 0, 0, 1,
            _('VAT Purchase Pool vs Marked Eligible'),
            fmts['title'],
        )
        period = '%s — %s' % (payload['date_from'], payload['date_to'])
        row = 2
        for label, value in [
            (_('Receive date (done)'), period),
            (_('Company'), payload['company_name']),
            (_('Generated at'), payload['generated_at']),
            (_('Pool'), _(
                'All qty lines on done purchase receipts (returns excluded); '
                'not limited to FG'
            )),
            (_('Eligible'), _(
                'FG lines on receipts with VAT API eligible = True'
            )),
        ]:
            sheet.write(row, 0, label, fmts['label'])
            sheet.write(row, 1, value, fmts['text'])
            row += 2
        sheet.write(row, 0, _('Metric'), fmts['header'])
        sheet.write(row, 1, _('Pool'), fmts['header'])
        sheet.write(row, 2, _('Eligible'), fmts['header'])
        row += 1
        pool = payload['comparison']['pool']
        elig = payload['comparison']['eligible']
        for key, label in [
            ('row_count', _('Rows')),
            ('receipt_count', _('Receipts')),
            ('product_count', _('Product codes')),
            ('total_qty', _('Total quantity')),
            ('total_amount', _('Total amount')),
        ]:
            sheet.write(row, 0, label, fmts['label'])
            pval = pool[key]
            eval_ = elig[key]
            fmt = fmts['number'] if isinstance(pval, float) else fmts['text']
            sheet.write(row, 1, pval, fmt)
            sheet.write(row, 2, eval_, fmt)
            row += 1
