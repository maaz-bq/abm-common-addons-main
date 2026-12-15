from odoo import fields, models, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class PurchaseDetailReport(models.TransientModel):
    _name = "product.wise.requisition.report.wizard"
    _description = "Product Wise Requisition Report Wizard"

    file_data = fields.Binary('Product Wise Requisition Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    product_id = fields.Many2one('product.product', string='Product', help="Main Product",
                                 domain="[('state', '=', 'approve')]")

    def date_constrains(self, start_date, end_date):
        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def product_wise_requisition_report_pdf(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        product_id = self.product_id.id

        # get data from sql
        data = self.requisition_report_sql(start_date, end_date, product_id)

        return self.env.ref(
            'requisition_management.product_wise_requisition_report_tmpl').with_context(landscape=True).report_action(
            self, data=data)

    def product_wise_requisition_report_excel(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        product_id = self.product_id.id

        # get data from sql
        data = self.requisition_report_sql(start_date, end_date, product_id)

        file_name = "Product Wise Requisition Report (%s - %s).xlsx" % (data['start_date'], data['end_date'])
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
        format8 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format9.set_border()

        sheet = workbook.add_worksheet('Product Wise Requisition Report')

        sheet.merge_range(0, 0, 0, 6, "Product Wise Requisition Report", format0)
        sheet.merge_range(1, 0, 1, 6, "Date Range: %s - %s" % (data['start_date'], data['end_date']), format0)
        sheet.merge_range(2, 0, 2, 6, 'Product: {0}'.format(data['product']), format0)

        sheet.write(3, 0, 'Requisition No', format1)
        sheet.write(3, 1, 'Demand Quantity', format1)
        sheet.write(3, 2, 'Purchase Quantity', format1)
        sheet.write(3, 3, 'Received Quantity', format1)
        sheet.write(3, 4, 'Remaining Quantity', format1)
        sheet.write(3, 5, 'Issued Quantity', format1)
        sheet.write(3, 6, 'Purchase Order', format1)

        row = 4
        col = 0

        total_qty = 0
        total_po_qty = 0
        total_issued_qty = 0
        total_received_qty = 0
        total_remaining_qty = 0

        for rec in data['csr']:
            sheet.write(row, col + 0, rec['req_no'], format4)
            sheet.write(row, col + 1, round(rec['qty'], 3), format4)
            total_qty = total_qty + rec['qty']
            sheet.write(row, col + 2, round(rec['po_qty'], 2), format4)
            total_po_qty = total_po_qty + rec['po_qty']
            sheet.write(row, col + 3, round(rec['received_qty'], 2), format4)
            total_received_qty = total_received_qty + rec['received_qty']
            sheet.write(row, col + 4, round(rec['remaining_qty'], 2), format4)
            total_remaining_qty = total_remaining_qty + rec['remaining_qty']
            sheet.write(row, col + 5, round(rec['issued_qty'], 2), format4)
            total_issued_qty = total_issued_qty + rec['issued_qty']
            sheet.write(row, col + 6, rec['purchase_ref'], format4)

            row = row + 1

        final_row = row
        final_col = 0
        sheet.write(final_row, final_col, 'Total:', format7)
        sheet.write(final_row, final_col + 1, round(total_qty, 3), format8)
        sheet.write(final_row, final_col + 2, round(total_po_qty, 2), format8)
        sheet.write(final_row, final_col + 3, round(total_received_qty, 2), format8)
        sheet.write(final_row, final_col + 4, round(total_remaining_qty, 2), format8)
        sheet.write(final_row, final_col + 5, round(total_issued_qty, 2), format8)
        sheet.write(final_row, final_col + 6, None, format8)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Product Wise Requisition Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=product.wise.requisition.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def requisition_report_sql(self, start_date, end_date, product_id):
        sql = """select rpl.demand_qty,rpl.product_id, rpl.issued_qty, rq.name, po.name as po_name, po.id as po_id  from requisition_product_line rpl
                 left join requisition_requisition rq on rq.id = rpl.requisition_id
                 left join purchase_order po on po.id = rpl.po_ref_id
                 where rpl.product_id = %s and DATE(rpl.create_date) between %s and %s and rq.state not in ('draft','cancel') order by rq.id desc """
        self._cr.execute(sql, [product_id, start_date, end_date])
        req_lines = self.env.cr.dictfetchall()
        print(req_lines)
        # product_domain = [('create_date', '>=', start_date), ('create_date', '<=', end_date), ('product_id', '=', product_id),
        #                   ('requisition_id.state', 'not in', ['draft','cancel'])]
        # product_ids = self.env['requisition.product.line'].search(product_domain, order='id desc')
        product_name = self.env['product.product'].browse(product_id)

        data_list = []
        for rec in req_lines:
            product_domain = self.env['purchase.order.line'].search(
                [('order_id', '=', rec['po_id']), ('product_id', '=', rec['product_id'])],limit=1)
            data_list.append({'req_no': rec['name'],
                              'qty': rec['demand_qty'],
                              'po_qty': product_domain.product_qty,
                              'received_qty': product_domain.qty_received,
                              'remaining_qty': product_domain.product_qty - product_domain.qty_received,
                              'issued_qty': rec['issued_qty'] if rec['issued_qty'] else 0,
                              'purchase_ref': rec['po_name']
                              })
        data = {
            'model': 'product.wise.requisition.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'start_date': start_date,
            'end_date': end_date,
            'product': product_name.name,
        }

        return data
