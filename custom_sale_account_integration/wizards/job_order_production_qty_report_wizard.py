from odoo import fields, models
from datetime import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class JobOrderProductionQtytWizard(models.TransientModel):
    _name = "job.order.production.report.wizard"
    _description = "Job Order Production Qty Report"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    file_data = fields.Binary('Job Order Production Qty')

    def job_order_production_qty_excel(self):
        start_date = datetime.strptime(
            str(self.start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(
            str(self.end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Job Order Production Qty (%s - %s).xlsx" % (
            start_date, end_date)
        file_pointer = BytesIO()
        sale_order_data = self.job_order_production_qty_data()['csr']

        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format(
            {'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format(
            {'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('left')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'right'})
        format3.set_border()
        format4 = workbook.add_format(
            {'font_size': 10, 'align': 'vcenter', 'bold': True})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format(
            {'font_size': 10, 'align': 'vcenter', 'bold': True})
        format5.set_align('right')
        format5.set_border()

        sheet = workbook.add_worksheet('Job Order Production Qty Report')

        sheet.merge_range(0, 0, 1, 15, 'Job Order Production Qty Report (%s - %s)' %
                          (start_date, end_date), format0)
        sheet.write(2, 0, 'S/NO', format1)
        sheet.write(2, 1, 'Date', format1)
        sheet.write(2, 2, 'Name of Customer', format1)
        sheet.write(2, 3, 'Product Name', format1)
        sheet.write(2, 4, 'Bill Person', format1)
        sheet.write(2, 5, 'Branch', format1)
        sheet.write(2, 6, 'Sale Order No.', format1)
        sheet.write(2, 7, 'On Hand Stock', format1)
        sheet.write(2, 8, 'Order Qty', format1)
        sheet.write(2, 9, 'Rate', format1)
        sheet.write(2, 10, 'Total Production Qty', format1)
        sheet.write(2, 11, 'Production', format1)
        sheet.write(2, 12, 'Delivery Qty', format1)
        sheet.write(2, 13, 'Undelivered Qty', format1)
        sheet.write(2, 14, 'Undelivered Amount', format1)
        sheet.write(2, 15, 'Due Production Qty', format1)

        row = 3
        col = 0

        sl = 1

        for data in sale_order_data:
            sheet.write(row, col, sl, format2)
            col += 1
            sheet.write(row, col, data['date'].strftime('%d-%b-%Y'), format2)
            col += 1
            sheet.write(row, col, data['customer'], format2)
            col += 1
            sheet.write(row, col, data['product_name'], format2)
            col += 1
            sheet.write(row, col, data['bill_person'], format2)
            col += 1
            sheet.write(row, col, data['branch'], format2)
            col += 1
            sheet.write(row, col, data['sale_order'], format2)
            col += 1
            sheet.write(row, col, data['on_hand_stock'], format2)
            col += 1
            sheet.write(row, col, data['order_qty'], format2)
            col += 1
            sheet.write(row, col, data['rate'], format2)
            col += 1
            sheet.write(row, col, data['total_production_qty'], format2)
            col += 1
            sheet.write(row, col, data['production'], format2)
            col += 1
            sheet.write(row, col, data['delivery_qty'], format2)
            col += 1
            sheet.write(row, col, data['undelivered_qty'], format2)
            col += 1
            sheet.write(row, col, data['undelivered_qty'] * data['rate'], format2)
            col += 1
            production_qty = max(data['total_production_qty'] - data['production'], 0) if data['undelivered_qty'] else 0
            sheet.write(row, col, production_qty, format2)

            row += 1
            col = 0
            sl += 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Job Order Production Qty Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=job.order.production.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def job_order_production_qty_data(self):

        sale_order_lines = self.env['sale.order.line'].search(
            [('order_id.state', '!=', 'cancel'), ('order_id.date_order', '>=', self.start_date), ('order_id.date_order', '<=', self.end_date)], order='order_id desc, product_id desc')

        data_list = []

        product_on_hand_stock = {}

        for order_line in sale_order_lines:
            order_line.check_availability()
            on_hand_stock = product_on_hand_stock[(order_line.product_id.id, order_line.order_id.shop_id.id)] if product_on_hand_stock.get((order_line.product_id.id, order_line.order_id.shop_id.id)) != None else order_line.available_stock
            data_list.append({
                'date': order_line.order_id.date_order,
                'customer': order_line.order_id.partner_id.name,
                'product_name': order_line.name,
                'bill_person': order_line.order_id.user_id.name,
                'branch': order_line.order_id.shop_id.name,
                'sale_order': order_line.order_id.name,
                # 'on_hand_stock': order_line.qty_available_frozen,
                'on_hand_stock': on_hand_stock,
                'order_qty': order_line.product_uom_qty,
                'rate': order_line.price_unit,
                # 'total_production_qty': max(order_line.product_uom_qty - order_line.available_stock, 0),
                'total_production_qty': 0 if order_line.product_uom_qty == order_line.qty_delivered else max(order_line.product_uom_qty - on_hand_stock, 0),
                'production': sum(order_line.fg_line_ids.filtered(lambda fg_line: fg_line.head_id.state == 'done').mapped('qty')),
                'delivery_qty': order_line.qty_delivered,
                'undelivered_qty': order_line.product_uom_qty - order_line.qty_delivered
            })

            if order_line.product_uom_qty == order_line.qty_delivered:
                continue

            if product_on_hand_stock.get((order_line.product_id.id, order_line.order_id.shop_id.id)) == None:
                product_on_hand_stock[(order_line.product_id.id, order_line.order_id.shop_id.id)] = max(order_line.available_stock - order_line.product_uom_qty, 0)
            else:
                product_on_hand_stock[(order_line.product_id.id, order_line.order_id.shop_id.id)] = max(product_on_hand_stock[(order_line.product_id.id, order_line.order_id.shop_id.id)] - order_line.product_uom_qty, 0)

        data = {
            'model': 'job.order.production.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'docs': self.env['job.order.production.report.wizard']
        }

        return data
