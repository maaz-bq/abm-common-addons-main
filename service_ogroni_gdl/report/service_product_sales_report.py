import datetime

from odoo import fields, models, _


class ServiceProductSalesReport(models.Model):
    _name = "service.product.sales.report"
    _description = "Service Product Sales Report"

    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    product = fields.Many2one('product.product', string='Product', help="Main Product")
    

    def service_product_sales_report_pdf(self):

        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        product = self._context.get('product', None)

        schedule_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date), ('state', '=', 'done')]

        service_orders = list()
        
        service_product_list = []
        service_product_sales = dict()
        gtotal_out_qty = 0
        gtotal_return_qty = 0
        gtotal_sold_qty = 0
        gtotal_out = 0
        gtotal_return = 0
        gtotal_discount = 0
        gtotal_actual_sale = 0
            
        schedules = schedule_obj.search(search_domain)
        
        for schedule in schedules:

            # so = schedule.order_no if schedule.order_no else schedule.independent_order_sc
            so = None
            if schedule.independent_order_sc:
                so = schedule.independent_order_sc
            else:
                so_obj = self.env['sale.order'].sudo()
                so = so_obj.search([('reference_ss', '=', schedule.id)])

            if product:

                for so_line in so.order_line:
                    if product == so_line.product_id.id:
                        service_orders.append(so)
                        break
                
            else:
                service_orders.append(so)

        for order in service_orders:

            for invoice in order.invoice_ids:

                # delivery
                if invoice.type == "out_invoice":
                    for product in invoice.invoice_line_ids:

                        if product.product_id.id in service_product_sales:

                            out_qty = service_product_sales[product.product_id.id]['out_qty'] + product.quantity
                            return_qty = service_product_sales[product.product_id.id]['return_qty'] if product.product_id.id in service_product_sales and 'return_qty' in service_product_sales[product.product_id.id] else 0
                            # sold_qty = service_product_sales[product.product_id.id]['sold_qty'] + product.product_id.quantity
                            out_amount = service_product_sales[product.product_id.id]['out_amount'] + (product.price_unit * product.quantity)
                            return_amount = service_product_sales[product.product_id.id]['return_amount'] if product.product_id.id in service_product_sales and 'return_amount' in service_product_sales[product.product_id.id] else 0
                            # sold_amount = service_product_sales[product.product_id.id]['sold_amount'] + (product.product_id.price_unit * product.product_id.quantity)

                            service_product_sales[product.product_id.id]['out_qty'] = out_qty
                            service_product_sales[product.product_id.id]['return_qty'] = return_qty
                            # service_product_sales[product.product_id.id]['sold_qty'] = sold_qty
                            service_product_sales[product.product_id.id]['out_amount'] = out_amount
                            service_product_sales[product.product_id.id]['return_amount'] = return_amount
                            # service_product_sales[product.product_id.id]['sold_amount'] = sold_amount
                        else:
                            product_name = product.product_id.name
                            out_qty = product.quantity
                            return_qty = service_product_sales[product.product_id.id]['return_qty'] if product.product_id.id in service_product_sales and 'return_qty' in service_product_sales[product.product_id.id] else 0
                            # sold_qty = product.product_id.quantity
                            out_amount = product.price_unit * product.quantity
                            return_amount = service_product_sales[product.product_id.id]['return_amount'] if product.product_id.id in service_product_sales and 'return_amount' in service_product_sales[product.product_id.id] else 0
                            # sold_amount = product.product_id.price_unit * product.product_id.quantity

                            service_product_sales[product.product_id.id] = {
                                'product_name': product_name,
                                'out_qty': out_qty,
                                'return_qty': return_qty,
                                # 'sold_qty': sold_qty,
                                'out_amount': out_amount,
                                'return_amount': return_amount,
                                # 'sold_amount': sold_amount
                            }

                # return
                elif invoice.type == "out_refund":

                    for product in invoice.invoice_line_ids:
                        if product.product_id.id in service_product_sales:

                                out_qty = service_product_sales[product.product_id.id]['out_qty'] if product.product_id.id in service_product_sales and 'out_qty' in service_product_sales[product.product_id.id] else 0
                                return_qty = service_product_sales[product.product_id.id]['return_qty'] + product.quantity
                                # sold_qty = service_product_sales[product.product_id.id]['sold_qty'] + product.product_id.quantity
                                out_amount = service_product_sales[product.product_id.id]['out_amount'] if product.product_id.id in service_product_sales and 'out_amount' in service_product_sales[product.product_id.id] else 0 # service_product_sales[product.product_id.id]['out_amount'] + (product.product_id.price_unit * product.product_id.quantity)
                                return_amount = service_product_sales[product.product_id.id]['return_amount'] + (product.price_unit * product.quantity)
                                # sold_amount = service_product_sales[product.product_id.id]['sold_amount'] + (product.product_id.price_unit * product.product_id.quantity)

                                service_product_sales[product.product_id.id]['out_qty'] = out_qty
                                service_product_sales[product.product_id.id]['return_qty'] = return_qty
                                # service_product_sales[product.product_id.id]['sold_qty'] = sold_qty
                                service_product_sales[product.product_id.id]['out_amount'] = out_amount
                                service_product_sales[product.product_id.id]['return_amount'] = return_amount
                                # service_product_sales[product.product_id.id]['sold_amount'] = sold_amount
                        else:
                            product_name = product.product_id.name
                            out_qty = service_product_sales[product.product_id.id]['out_qty'] if product.product_id.id in service_product_sales and 'out_qty' in service_product_sales[product.product_id.id] else 0
                            return_qty = product.quantity
                            # sold_qty = 0 # product.product_id.quantity
                            out_amount = service_product_sales[product.product_id.id]['out_amount'] if product.product_id.id in service_product_sales and 'out_amount' in service_product_sales[product.product_id.id] else 0 # product.product_id.price_unit * product.product_id.quantity
                            return_amount = product.price_unit * product.quantity
                            # sold_amount = product.product_id.price_unit * product.product_id.quantity

                            service_product_sales[product.product_id.id] = {
                                'product_name': product_name,
                                'out_qty': out_qty,
                                'return_qty': return_qty,
                                # 'sold_qty': sold_qty,
                                'out_amount': out_amount,
                                'return_amount': return_amount,
                                # 'sold_amount': sold_amount
                            }

        # calculate sold_qty and sold_amount
        for prd in service_product_sales:
            service_product_sales[prd]['sold_qty'] = service_product_sales[prd]['out_qty'] - service_product_sales[prd]['return_qty']
            service_product_sales[prd]['sold_amount'] = service_product_sales[prd]['out_amount'] - service_product_sales[prd]['return_amount']
        
        # prepare service_product_list
        for sps in service_product_sales:

            if self._context.get('product', None):
                if sps == self._context.get('product', None):
                    gtotal_out_qty += service_product_sales[sps]['out_qty']
                    gtotal_return_qty += service_product_sales[sps]['return_qty']
                    gtotal_sold_qty += service_product_sales[sps]['sold_qty']

                    gtotal_out += service_product_sales[sps]['out_amount']
                    gtotal_return += service_product_sales[sps]['return_amount']
                    gtotal_actual_sale += service_product_sales[sps]['sold_amount']

                    vals = {
                        'product_name': service_product_sales[sps]['product_name'],
                        'out_qty': service_product_sales[sps]['out_qty'],
                        'return_qty': service_product_sales[sps]['return_qty'],
                        'sold_qty': service_product_sales[sps]['sold_qty'],
                        'out_amount': service_product_sales[sps]['out_amount'],
                        'return_amount': service_product_sales[sps]['return_amount'],
                        'sold_amount': service_product_sales[sps]['sold_amount'],
                    }
                    service_product_list.append(vals)
            else:
                gtotal_out_qty += service_product_sales[sps]['out_qty']
                gtotal_return_qty += service_product_sales[sps]['return_qty']
                gtotal_sold_qty += service_product_sales[sps]['sold_qty']
                gtotal_out += service_product_sales[sps]['out_amount']
                gtotal_return += service_product_sales[sps]['return_amount']
                gtotal_actual_sale += service_product_sales[sps]['sold_amount']

                vals = {
                    'product_name': service_product_sales[sps]['product_name'],
                    'out_qty': service_product_sales[sps]['out_qty'],
                    'return_qty': service_product_sales[sps]['return_qty'],
                    'sold_qty': service_product_sales[sps]['sold_qty'],
                    'out_amount': service_product_sales[sps]['out_amount'],
                    'return_amount': service_product_sales[sps]['return_amount'],
                    'sold_amount': service_product_sales[sps]['sold_amount'],
                }
                service_product_list.append(vals)

        data = {
            'model': 'service.schedule',
            'form': self.read()[0],
            'ss': service_product_list,
            'from_date': datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'gtotal_out_qty': gtotal_out_qty,
            'gtotal_return_qty': gtotal_return_qty,
            'gtotal_sold_qty': gtotal_sold_qty,
            'gtotal_out': gtotal_out,
            'gtotal_return': gtotal_return,
            'gtotal_actual_sale': gtotal_actual_sale
        }


        return self.env.ref('service_ogroni_gdl.service_product_sales_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def service_product_sales_report_excel(self):

        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        product = self._context.get('product', None)

        data = {
            'from_date': self._context.get('from_date'), 
            'to_date': self._context.get('to_date'),
            'product': self._context.get('product'),
        }

        return self.env.ref('service_ogroni_gdl.report_service_product_sales_xlsx').with_context().report_action(self, data=data)


class ServiceProductSalesReportXlsx(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.report_print_service_product_sales'
    _description = 'Service Product Sales Excel Report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        format0 = workbook.add_format({'font_size': 18, 'align': 'vcenter', 'bold': True})
        format1 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format2 = workbook.add_format({'font_size': 12, 'align': 'vcenter', })
        sheet = workbook.add_worksheet('Service Product Sales')
        
        from_date = data.get('from_date', None)
        to_date = data.get('to_date', None)
        product = data.get('product', None)

        # sheet.right_to_left()
        
        sheet.set_column(3, 3, 50)
        sheet.set_column(2, 2, 30)
        sheet.write(0, 2, 'Service Product Sales Report: (From: {0} To: {1})'.format(datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'), datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y')), format0)
        sheet.write(2, 2, 'PRODUCT NAME', format1)
        sheet.write(2, 3, 'OUT QTY.', format1)
        sheet.write(2, 4, 'RETURN QTY.', format1)
        sheet.write(2, 5, 'SOLD QTY.', format1)
        sheet.write(2, 6, 'OUT AMOUNT (BDT)', format1)
        sheet.write(2, 7, 'RETURN AMOUNT (BDT)', format1)
        sheet.write(2, 8, 'SOLD AMOUNT (BDT)', format1)
        
        row = 3
        col = 2

        schedule_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date)]

        service_orders = list()
        
        service_product_list = []
        service_product_sales = dict()
            
        schedules = schedule_obj.search(search_domain)
        
        for schedule in schedules:

            so = schedule.order_no if schedule.order_no else schedule.independent_order_sc

            if product:

                for so_line in so.order_line:
                    if product == so_line.product_id.id:
                        service_orders.append(so)
                        break
                
            else:
                service_orders.append(so)
        
        for order in service_orders:

            for invoice in order.invoice_ids:

                # delivery
                if invoice.type == "out_invoice":
                    for product in invoice.invoice_line_ids:

                        if product.product_id.id in service_product_sales:

                            out_qty = service_product_sales[product.product_id.id]['out_qty'] + product.quantity
                            return_qty = 0
                            # sold_qty = service_product_sales[product.product_id.id]['sold_qty'] + product.product_id.quantity
                            out_amount = service_product_sales[product.product_id.id]['out_amount'] + (product.price_unit * product.quantity)
                            return_amount = 0
                            # sold_amount = service_product_sales[product.product_id.id]['sold_amount'] + (product.product_id.price_unit * product.product_id.quantity)

                            service_product_sales[product.product_id.id]['out_qty'] = out_qty
                            service_product_sales[product.product_id.id]['return_qty'] = return_qty
                            # service_product_sales[product.product_id.id]['sold_qty'] = sold_qty
                            service_product_sales[product.product_id.id]['out_amount'] = out_amount
                            service_product_sales[product.product_id.id]['return_amount'] = return_amount
                            # service_product_sales[product.product_id.id]['sold_amount'] = sold_amount
                        else:
                            product_name = product.product_id.name
                            out_qty = product.quantity
                            return_qty = 0
                            # sold_qty = product.product_id.quantity
                            out_amount = product.price_unit * product.quantity
                            return_amount = 0
                            # sold_amount = product.product_id.price_unit * product.product_id.quantity

                            service_product_sales[product.product_id.id] = {
                                'product_name': product_name,
                                'out_qty': out_qty,
                                'return_qty': return_qty,
                                # 'sold_qty': sold_qty,
                                'out_amount': out_amount,
                                'return_amount': return_amount,
                                # 'sold_amount': sold_amount
                            }

                # return
                elif invoice.type == "out_refund":

                    if product.product_id.id in service_product_sales:

                            out_qty = 0 # service_product_sales[product.product_id.id]['out_qty'] + product.product_id.quantity
                            return_qty = service_product_sales[product.product_id.id]['out_qty'] + product.quantity
                            # sold_qty = service_product_sales[product.product_id.id]['sold_qty'] + product.product_id.quantity
                            out_amount = 0 # service_product_sales[product.product_id.id]['out_amount'] + (product.product_id.price_unit * product.product_id.quantity)
                            return_amount = service_product_sales[product.product_id.id]['out_amount'] + (product.price_unit * product.quantity)
                            # sold_amount = service_product_sales[product.product_id.id]['sold_amount'] + (product.product_id.price_unit * product.product_id.quantity)

                            service_product_sales[product.product_id.id]['out_qty'] = out_qty
                            service_product_sales[product.product_id.id]['return_qty'] = return_qty
                            # service_product_sales[product.product_id.id]['sold_qty'] = sold_qty
                            service_product_sales[product.product_id.id]['out_amount'] = out_amount
                            service_product_sales[product.product_id.id]['return_amount'] = return_amount
                            # service_product_sales[product.product_id.id]['sold_amount'] = sold_amount
                    else:
                        product_name = product.product_id.name
                        out_qty = 0
                        return_qty = product.quantity
                        # sold_qty = 0 # product.product_id.quantity
                        out_amount = 0 # product.product_id.price_unit * product.product_id.quantity
                        return_amount = product.price_unit * product.quantity
                        # sold_amount = product.product_id.price_unit * product.product_id.quantity

                        service_product_sales[product.product_id.id] = {
                            'product_name': product_name,
                            'out_qty': out_qty,
                            'return_qty': return_qty,
                            # 'sold_qty': sold_qty,
                            'out_amount': out_amount,
                            'return_amount': return_amount,
                            # 'sold_amount': sold_amount
                        }

        # calculate sold_qty and sold_amount
        for prd in service_product_sales:
            service_product_sales[prd]['sold_qty'] = service_product_sales[prd]['out_qty'] - service_product_sales[prd]['return_qty']
            service_product_sales[prd]['sold_amount'] = service_product_sales[prd]['out_amount'] - service_product_sales[prd]['return_amount']
        
        # prepare service_product_list
        for sps in service_product_sales:

            if self._context.get('product', None):
                if sps == self._context.get('product', None):
                    vals = {
                        'product_name': service_product_sales[sps]['product_name'],
                        'out_qty': service_product_sales[sps]['out_qty'],
                        'return_qty': service_product_sales[sps]['return_qty'],
                        'sold_qty': service_product_sales[sps]['sold_qty'],
                        'out_amount': service_product_sales[sps]['out_amount'],
                        'return_amount': service_product_sales[sps]['return_amount'],
                        'sold_amount': service_product_sales[sps]['sold_amount'],
                    }
                    service_product_list.append(vals)
            else:

                vals = {
                    'product_name': service_product_sales[sps]['product_name'],
                    'out_qty': service_product_sales[sps]['out_qty'],
                    'return_qty': service_product_sales[sps]['return_qty'],
                    'sold_qty': service_product_sales[sps]['sold_qty'],
                    'out_amount': service_product_sales[sps]['out_amount'],
                    'return_amount': service_product_sales[sps]['return_amount'],
                    'sold_amount': service_product_sales[sps]['sold_amount'],
                }
                service_product_list.append(vals)
        
        for sp in service_product_list:

            sheet.write(row, col, sp['product_name'], format2)
            col += 1
            sheet.write(row, col, sp['out_qty'], format2)
            col += 1
            sheet.write(row, col, sp['return_qty'], format2)
            col += 1
            sheet.write(row, col, sp['sold_qty'], format2)
            col += 1
            sheet.write(row, col, sp['out_amount'], format2)
            col += 1
            sheet.write(row, col, sp['return_amount'], format2)
            col += 1
            sheet.write(row, col, sp['sold_amount'], format2)
            col += 1
            
            row += 1
            col -= 7
