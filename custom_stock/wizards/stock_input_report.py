from odoo import fields, models, _, api
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class CurrentStockReport(models.TransientModel):
    _name = "stock.input.report.wizard"
    _description = "Stock Input/Output Report"

    file_data = fields.Binary('Stock Input Report')

    report_type = fields.Selection([
        ('01', 'Input Report'),
        ('02', 'Output Report')
    ], string='Report Type', required=True, default='01')

    location_id = fields.Many2many('stock.location', string='Location', domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")
    date_from = fields.Date(string='Start Date', required=True)
    date_to = fields.Date(string='End Date', required=True)

    def _get_report_file_name(self):
        if self.report_type == '01':
            return 'Stock Input Report'
        elif self.report_type == '02':
            return 'Stock Output Report'

    def stock_input_report_excel(self):
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        # main header formatting
        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        # column header formatting
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('right')
        format3.set_border()

        # body formatting
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('center')
        format5.set_border()
        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format6.set_align('right')
        format6.set_border()

        # grand total formatting
        format7 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format7.set_border()
        format7.set_align('right')
        format8 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format9.set_border()

        file_name = self._get_report_file_name() + f" {self.date_from.strftime('%d-%m-%Y')} - {self.date_to.strftime('%d-%m-%Y')}.xlsx"

        sheet = workbook.add_worksheet(file_name.split('.xlsx')[0])

        sheet.merge_range(0, 0, 0, 15, self.env.company.name, format0)
        sheet.merge_range(1, 0, 1, 15, self.env.company.street, format2)

        sheet.merge_range(2, 0, 2, 15, file_name.split('.xlsx')[0], format2)
        
        sheet.write(3, 12, 'Date From', format1)
        sheet.write(3, 13, self.date_from.strftime('%d-%m-%Y'), format1)

        sheet.write(3, 14, 'Date To', format1)
        sheet.write(3, 15, self.date_to.strftime('%d-%m-%Y'), format1)

        sheet.write(4, 0, 'Sl No', format1)
        sheet.write(4, 1, 'Date', format1)
        sheet.write(4, 2, 'Product', format1)
        sheet.write(4, 3, 'Source No', format1)
        sheet.write(4, 4, 'Source Date', format1)
        sheet.write(4, 5, 'Customer / Vendor Name', format2)
        sheet.write(4, 6, 'Reference / DN No', format3)
        sheet.write(4, 7, 'Challan Number', format3)
        sheet.write(4, 8, 'Delivery Qty.', format3)
        sheet.write(4, 9, 'Qty Type', format3)
        sheet.write(4, 10, 'Unit Price', format3)
        sheet.write(4, 11, 'Total Amount', format3)
        sheet.write(4, 12, 'Entry By', format3)
        sheet.write(4, 13, 'Remarks', format3)
        sheet.write(4, 14, 'From', format3)
        sheet.write(4, 15, 'To', format3)

        row = 5
        col = 0
        sl = 1

        domain = [
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('state', '=', 'done')
        ]

        if self.report_type == '01':
            domain.append(('location_dest_id.usage', '=', 'internal'))
            if self.location_id:
                domain.append(('location_dest_id', 'in', tuple(self.location_id.ids)))
        if self.report_type == '02':
            domain.append(('location_id.usage', '=', 'internal'))
            if self.location_id:
                domain.append(('location_id', 'in', tuple(self.location_id.ids)))

        stock_move_lines = self.env['stock.move.line'].search(domain)

        for move_line in stock_move_lines:
            origin_record = move_line.sale_id or move_line.po_id or move_line.production_id or move_line.picking_id.requisition_id

            sheet.write(row, 0, sl, format3)
            sheet.write(row, 1, move_line.date.strftime('%d-%m-%Y'), format3)
            sheet.write(row, 2, move_line.product_id.name, format3)

            if origin_record:
                date_value = (
                    getattr(origin_record, 'date', None) or
                    getattr(origin_record, 'date_order', None) or
                    getattr(origin_record, 'mo_date', None) or
                    getattr(origin_record, 'requisition_date', None) or
                    False
                )
                
                sheet.write(row, 3, origin_record.name, format3)
                sheet.write(row, 12, origin_record.user_id.name or '', format3)

                if date_value:
                    sheet.write(row, 4, date_value.strftime('%d-%m-%Y'), format3)
                else:
                    sheet.write(row, 4, '', format3)
            elif move_line.picking_id.picking_type_id.code == 'internal':
                sheet.write(row, 3, 'Internal Transfer', format3)
                sheet.write(row, 4, move_line.picking_id.date_done.strftime('%d-%m-%Y'), format3)
                sheet.write(row, 12, move_line.picking_id.user_id.name or '', format3)
            else:
                sheet.write(row, 3, '', format3)
                sheet.write(row, 4, '', format3)
                sheet.write(row, 12, '', format3)

            sheet.write(row, 5, move_line.customer_id.name or '', format3)
            sheet.write(row, 6, move_line.reference, format3)

            sheet.write(row, 7, move_line.picking_id.challan_no or '', format3)

            sheet.write(row, 8, move_line.qty_done, format3)
            sheet.write(row, 9, move_line.product_uom_id.name, format3)
            sheet.write(row, 10, move_line.price_unit, format3)
            sheet.write(row, 11, move_line.total_cost, format3)

            sheet.write(row, 13, move_line.picking_id.return_reason or '', format3)
            sheet.write(row, 14, move_line.location_id.name or '', format3)
            sheet.write(row, 15, move_line.location_dest_id.name or '', format3)
            
            row += 1
            sl += 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Stock Input/Output Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=stock.input.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }