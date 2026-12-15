import datetime

from odoo import fields, models


class ServiceMaintainingReportPdf(models.Model):
    _name = "service.maintaining.report.pdf"
    _description = "Service Maintaining Report PDF"

    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    technician = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
    state = fields.Selection([
        ('requested', 'Requested'),
        ('pending', 'Pending'),
        ('confirm', 'Confirm'),
        ('rescheduled', 'Rescheduled'),
        ('incomplete', 'Incomplete'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
        ], string='Status', copy=False, index=True, default='pending')

    def service_maintaining_report_pdf(self):

        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        technician = self._context.get('technician', None)

        service_obj = self.env['service.schedule'].sudo()
        # search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date), ('state', "=", 'confirm'), ('order_no', '!=', False)]
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date), ('state', "=", 'done')]
        """
        if from_date and to_date:
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search([])
        """
        if technician:
            search_domain.append(('technician_name', '=', technician))
        service_schedules = service_obj.search(search_domain)

        service_list = []
        gtotal_out = 0
        gtotal_return = 0
        gtotal_discount = 0
        gtotal_actual_sale = 0

        # technician
        technician_name = None
        if technician:
            technician_name = self.env['hr.employee'].sudo().browse([technician]).name

        for schedule in service_schedules:

            """
            if schedule.order_no and schedule.service_date.strftime('%d-%b-%Y') == schedule.order_no.date_order.strftime('%d-%b-%Y'):
                discount_sale = 0.0
                total_out = 0.0
                total_return = 0.0
                actual_sale = 0.0

                main_products = ''

                for p in schedule.order_no.order_line:
                    main_products += p.product_id.name + ", "

                # main products
                main_products_total = schedule.order_no.amount_total
                main_so = schedule.order_no
                if main_so:
                    for invoice in main_so.invoice_ids:

                        for inv_line in invoice.invoice_line_ids:
                            if inv_line.product_id.name == "Sales Discount":
                                discount_sale += (inv_line.price_unit * inv_line.quantity)

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return += invoice.amount_total

                # actual_sale
                actual_sale = total_out - total_return - discount_sale

                vals = {
                    'service_create_date': schedule.order_no.create_date.strftime('%d-%b-%Y %H:%M:%S'),
                    'service_no': None,
                    'service_date': None,
                    'customer_name': schedule.customer.name if schedule.customer.name else None,
                    'customer_mobile': schedule.customer.mobile if schedule.customer.mobile else None,
                    'product_name': main_products,
                    'payment_type': None,
                    'technician_name': None,
                    'total_out': total_out,
                    'total_return': total_return,
                    'actual_sale': actual_sale,
                    'discount_sale': discount_sale,
                    'customer_feedback': None,
                    'customer_comment': None,
                    'service_dept_comment': None,
                }

                gtotal_out += total_out
                gtotal_return += total_return
                gtotal_discount += discount_sale
                gtotal_actual_sale += actual_sale

                service_list.append(vals)
            """

            address = ''
            product_names = ''
            product_problem = ''
            discount_sale = 0.0
            total_out = 0.0
            total_return = 0.0
            actual_sale = 0.0

            # preparing address
            delivery = schedule.installation_address
            address = delivery.street + ", " if delivery.street else '' + \
                delivery.street2 + ", " if delivery.street2 else '' + \
                delivery.zip if delivery.zip else ''

            if address and address.endswith(', '):
                address = address[:-2]            

            # preparing product name
            for product in schedule.ss_products:
                product_names += str(product.product.name) + ", " if product.product else ''
            
            if product_names and product_names.endswith(', '):
                product_names = product_names[:-2]
            
            if not product_names:
                product_names = ''

            # preparing next_service_date and last_service_date
            next_service_date = ''
            last_service_date = ''
            services = service_obj.search([('order_no', '=', schedule.order_no.id), ('state', '=', 'pending')])
            if services:
                count = 1
                for service in services:
                    
                    if count == 1:

                        next_service_date = service.service_date.strftime('%Y-%m-%d') if service.service_date else None,
                    if count == len(services):
                        last_service_date = service.service_date.strftime('%Y-%m-%d') if service.service_date else None,
                    
                    count += 1
            
            if next_service_date and type(next_service_date) == tuple:
                next_service_date = next_service_date[0]

            if last_service_date and type(last_service_date) == tuple:
                last_service_date = last_service_date[0]
            
            # preparing required_parts_name_and_qty 
            required_parts_name_and_qty = ''
            for parts in schedule.schedule_line:
                required_parts_name_and_qty += str(parts.name.name) + ": " + str(parts.quantity) + ", "

            if required_parts_name_and_qty.endswith(', '):
                required_parts_name_and_qty = required_parts_name_and_qty[:-2]

            warranty_expiry_date = ''
            if schedule.order_no and schedule.order_no.warranty_expiry_date:
                warranty_expiry_date = schedule.order_no.warranty_expiry_date.strftime('%Y-%m-%d')
            else:
                warranty_expiry_date = None
            
            # total_out and total_return
            so = None
            if schedule.independent_order_sc:
                so = schedule.independent_order_sc
            else:
                so_obj = self.env['sale.order'].sudo()
                service_order = so_obj.search(
                    ['&', ('so_for', '=', 'service_order'), ('reference_ss', '=', schedule.id)])
                if service_order:
                    so = service_order
            # so = schedule.order_no if schedule.order_no else schedule.independent_order_sc
            if so:
                for invoice in so.invoice_ids:
                    if invoice.state != 'posted':
                        continue

                    # delivery
                    if invoice.type == "out_invoice":
                        total_out += invoice.amount_total
                    # return
                    elif invoice.type == "out_refund":
                        #total_return += invoice.amount_total
                        total_return += invoice.amount_total

                    for inv_line in invoice.invoice_line_ids:
                        #if inv_line.product_id.name == "Sales Discount":
                        if inv_line.product_id.free_paid_type == "discount":
                            #discount_sale += (inv_line.price_unit * inv_line.quantity)
                            discount_sale += (inv_line.price_total) * (-1)
                            #total_return -= discount_sale

            # actual_sale
            actual_sale = total_out - total_return #- discount_sale

            total_out = total_out+discount_sale #out before discount

            # prepare feedback
            feedback_obj = self.env['customer.feedback'].sudo()
            feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

            # technician and co-technician
            technicians = schedule.technician_name.name if schedule.technician_name else None
            if schedule.co_technician:
                technicians += ", " + schedule.co_technician

            vals = {
                'service_create_date': schedule.create_date.strftime('%d-%b-%Y %H:%M:%S'),
                'service_no': schedule.name,
                'service_date': schedule.service_date.strftime('%d-%b-%Y') if schedule.service_date else None,
                'next_service_date': next_service_date,
                'technician_name': technicians,
                'service_zone': schedule.gdl_zone.name if schedule.gdl_zone else None,
                'product_name': product_names,
                'required_parts_name_and_qty': required_parts_name_and_qty if required_parts_name_and_qty else None,
                'last_service_date': last_service_date,
                'sold_date': schedule.order_no.date_order.strftime('%Y-%m-%d') if schedule.order_no else None,
                'warranty_exp': warranty_expiry_date,
                'customer_name': schedule.customer.name if schedule.customer.name else None,
                'customer_mobile': schedule.customer.mobile if schedule.customer.mobile else None,
                'address': address,
                'alternative_contact': schedule.customer.secondary_mobile,
                'payment_type': str(schedule.payment_type).title() if schedule.payment_type else None,
                'total_out': total_out,
                'total_return': total_return,
                'actual_sale': actual_sale,
                'customer_feedback': feedback[0].rating if feedback else None,
                'customer_comment': feedback[0].comment if feedback else None,
                'service_dept_comment': feedback[0].comment_from_service if feedback else None,
                'discount_sale': discount_sale,
            }

            gtotal_out += total_out
            gtotal_return += total_return
            gtotal_discount += discount_sale
            gtotal_actual_sale += actual_sale

            service_list.append(vals)

        data = {
            'model': 'service.schedule',
            'form': self.read()[0],
            'ss': service_list,
            'from_date': datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'technician': technician_name,
            'gtotal_out': gtotal_out,
            'gtotal_return': gtotal_return,
            'gtotal_discount': gtotal_discount,
            'gtotal_actual_sale': gtotal_actual_sale
        }

        
        
        return self.env.ref('service_ogroni_gdl.service_maintaining_report_pdf_tmpl').with_context(landscape=True).report_action(self, data=data)

    def service_maintaining_report_excel(self):

        technician = self._context.get('technician', None)

        data = {
            'from_date': self._context.get('from_date'), 
            'to_date': self._context.get('to_date')
        }

        if technician:
            data['technician'] = technician

        return self.env.ref('service_ogroni_gdl.report_service_sales_xlsx').with_context().report_action(self, data=data)

class ConsolidatedScheduleReportXlsx(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.report_print_sales_service'
    _description = 'Consolidated Schedule Excel Report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        format0 = workbook.add_format({'font_size': 18, 'align': 'vcenter', 'bold': True})
        format1 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format2 = workbook.add_format({'font_size': 12, 'align': 'vcenter', })
        sheet = workbook.add_worksheet('Service Sales')

        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        technician = self._context.get('technician', None)

        # sheet.right_to_left()
        
        sheet.set_column(3, 3, 50)
        sheet.set_column(2, 2, 30)
        sheet.write(0, 2, 'Service Sales Report: (From: {0} To: {1})'.format(datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'), datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y')), format0)
        sheet.write(2, 2, 'Created Date', format1)
        sheet.write(2, 3, 'Schedule No.', format1)
        sheet.write(2, 4, 'Service Date', format1)
        sheet.write(2, 5, 'Customer Name', format1)
        sheet.write(2, 6, 'Mobile', format1)
        sheet.write(2, 7, 'Product Name', format1)
        sheet.write(2, 8, 'Free/Paid', format1)
        sheet.write(2, 9, 'Technician Name', format1)
        sheet.write(2, 10, 'Out (BDT)', format1)
        sheet.write(2, 11, 'Return (BDT)', format1)
        sheet.write(2, 12, 'Actual Sales (BDT)', format1)
        sheet.write(2, 13, 'Customer Feedback', format1)
        sheet.write(2, 14, 'Customer Comment', format1)
        sheet.write(2, 15, 'Service Dept. Comment', format1)
        # sheet.write(2, 13, 'Service Name', format1)
        row = 3
        col = 2

        service_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date), ('state', "=", 'confirm'), ('order_no', '!=', False)]
        """
        if from_date and to_date:
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search([])
        """
        if technician:
            search_domain.append(('technician_name', '=', technician))
        service_schedules = service_obj.search(search_domain)

        service_list = []

        # technician
        technician_name = None
        if technician:
            technician_name = self.env['hr.employee'].sudo().browse([technician]).name

        for schedule in service_schedules:
            address = ''
            product_names = ''
            product_problem = ''
            total_out = 0.0
            total_return = 0.0
            actual_sale = 0.0

            # preparing address
            delivery = schedule.installation_address
            address = delivery.street + ", " if delivery.street else '' + \
                delivery.street2 + ", " if delivery.street2 else '' + \
                delivery.zip if delivery.zip else ''

            if address and address.endswith(', '):
                address = address[:-2]            

            # preparing product name
            for product in schedule.ss_products:
                product_names += str(product.product.name) + ", " if product.product else ''
            
            if product_names and product_names.endswith(', '):
                product_names = product_names[:-2]
            
            if not product_names:
                product_names = ''

            # preparing next_service_date and last_service_date
            next_service_date = ''
            last_service_date = ''
            services = service_obj.search([('order_no', '=', schedule.order_no.id), ('state', '=', 'pending')])
            if services:
                count = 1
                for service in services:
                    
                    if count == 1:

                        next_service_date = service.service_date.strftime('%Y-%m-%d') if service.service_date else None,
                    if count == len(services):
                        last_service_date = service.service_date.strftime('%Y-%m-%d') if service.service_date else None,
                    
                    count += 1
            
            if next_service_date and type(next_service_date) == tuple:
                next_service_date = next_service_date[0]

            if last_service_date and type(last_service_date) == tuple:
                last_service_date = last_service_date[0]
            
            # preparing required_parts_name_and_qty 
            required_parts_name_and_qty = ''
            for parts in schedule.schedule_line:
                required_parts_name_and_qty += str(parts.name.name) + ": " + str(parts.quantity) + ", "

            if required_parts_name_and_qty.endswith(', '):
                required_parts_name_and_qty = required_parts_name_and_qty[:-2]

            warranty_expiry_date = ''
            if schedule.order_no and schedule.order_no.warranty_expiry_date:
                warranty_expiry_date = schedule.order_no.warranty_expiry_date.strftime('%Y-%m-%d')
            else:
                warranty_expiry_date = None
            
            # total_out and total_return
            so = None
            if schedule.independent_order_sc:
                so = schedule.independent_order_sc
            else:
                so_obj = self.env['sale.order'].sudo()
                service_order = so_obj.search(
                    ['&', ('so_for', '=', 'service_order'), ('reference_ss', '=', schedule.id)])
                if service_order:
                    so = service_order
            # so = schedule.order_no if schedule.order_no else schedule.independent_order_sc
            if so:
                for invoice in so.invoice_ids:

                    # delivery
                    if invoice.type == "out_invoice":
                        total_out += invoice.amount_total
                    # return
                    elif invoice.type == "out_refund":
                        total_return += invoice.amount_total

            # actual_sale
            actual_sale = total_out - total_return

            # prepare feedback
            feedback_obj = self.env['customer.feedback'].sudo()
            feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

            sheet.write(row, col, schedule.create_date.strftime('%d-%b-%Y %H:%M:%S'), format2) 
            col += 1
            sheet.write(row, col, schedule.name, format2) 
            col += 1
            sheet.write(row, col, schedule.service_date.strftime('%d-%b-%Y') if schedule.service_date else '', format2) 
            col += 1
            sheet.write(row, col, schedule.customer.name if schedule.customer.name else '', format2)
            col += 1
            sheet.write(row, col, schedule.customer.mobile if schedule.customer.mobile else '', format2) 
            col += 1
            sheet.write(row, col, product_names, format2)
            col += 1
            sheet.write(row, col, str(schedule.payment_type).title() if schedule.payment_type else '', format2)
            col += 1
            sheet.write(row, col, schedule.technician_name.name if schedule.technician_name.name else '', format2)
            col += 1
            sheet.write(row, col, total_out, format2)
            col += 1
            sheet.write(row, col, total_return, format2)
            col += 1
            sheet.write(row, col, actual_sale, format2)
            col += 1
            sheet.write(row, col, feedback[0].rating if feedback else '', format2)
            col += 1
            sheet.write(row, col, feedback[0].comment if feedback else '', format2)
            col += 1
            sheet.write(row, col, feedback[0].comment_from_service if feedback else '', format2)
            col += 1
            
            row += 1
            col -= 14
