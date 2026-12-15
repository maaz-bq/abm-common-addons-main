# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models, _


class VatSaleSyncstateReportXlsxBase(models.AbstractModel):
    _name = 'vat.sale.syncstate.report.xlsx.base'
    _description = 'Shared XLSX layout for sync-state grain reports'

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
            'qty': workbook.add_format({
                'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'border': 1,
                'num_format': '#,##0.0000',
            }),
            'label': workbook.add_format({
                'font_size': 10, 'bold': True, 'align': 'left', 'valign': 'vcenter',
                'border': 1, 'bg_color': '#F2F2F2',
            }),
            'total': workbook.add_format({
                'font_size': 10, 'bold': True, 'align': 'right', 'valign': 'vcenter',
                'border': 1, 'bg_color': '#FFF2CC', 'num_format': '#,##0.00',
            }),
            'bool': workbook.add_format({
                'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'border': 1,
            }),
        }

    def _write_table(self, sheet, row, col, headers, rows, fmts, col_formats=None):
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
