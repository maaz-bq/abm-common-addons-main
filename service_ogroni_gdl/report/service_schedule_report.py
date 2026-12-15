import datetime

from odoo import fields, models, _


class ServiceScheduleReport(models.Model):
    _name = "service.schedule.report"
    _description = "Service Schedule Report"

    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')

    def service_schedule_report(self):
        """
        {'lang': 'en_US', 'tz': 'Asia/Dhaka', 'uid': 2, 'allowed_company_ids': [1], 'from_date': '2020-09-27', 'to_date': '2020-10-13'}
        """
        # service_obj = self.env['service.schedule'].sudo()
        # ss_data = service_obj.search(['&', ('service_date', '>', self._context.get('from_date')), ('service_date', '<', self._context.get('to_date'))])
        # ss_data = service_obj.search([])
        # self.ss_data = ss_data
        data = {'from_date': self._context.get('from_date'), 'to_date': self._context.get('to_date')}
        return self.env.ref('service_ogroni_gdl.report_ss_xlsx').with_context().report_action(self, data=data)


class ServiceScheduleReportXlsx(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.report_print_ss'
    _description = 'Service Schedule Excel Report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        format0 = workbook.add_format({'font_size': 18, 'align': 'vcenter', 'bold': True})
        format1 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format2 = workbook.add_format({'font_size': 12, 'align': 'vcenter', })
        sheet = workbook.add_worksheet('Service Schedule')
        """
        {'context': {'tz': 'Asia/Dhaka', 'uid': 2, 'allowed_company_ids': [1], 'active_model': 'service.schedule', 'active_domain': [], 'from_date': '2020-10-06', 'to_date': '2020-10-19', 'active_id': 16, 'active_ids': [53]}, 'data': '["/report/xlsx/service_ogroni_gdl.report_print_ss?options=%7B%22from_date%22%3A%222020-10-06%22%2C%22to_date%22%3A%222020-10-19%22%7D&context=%7B%22lang%22%3A%22en_US%22%2C%22tz%22%3A%22Asia%2FDhaka%22%2C%22uid%22%3A2%2C%22allowed_company_ids%22%3A%5B1%5D%2C%22active_model%22%3A%22service.schedule%22%2C%22active_domain%22%3A%5B%5D%2C%22from_date%22%3A%222020-10-06%22%2C%22to_date%22%3A%222020-10-19%22%2C%22active_id%22%3A16%2C%22active_ids%22%3A%5B53%5D%7D","xlsx"]', 'token': 'dummy-because-api-expects-one', 'from_date': '2020-10-06', 'to_date': '2020-10-19'}
        """

        from_date = data.get('from_date', None)
        to_date = data.get('to_date', None)
        state = data.get('state', None)
        technician = data.get('technician', None)

        service_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date)]

        """
        if from_date and to_date:
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search([])
        """
        if state != 'all':
            search_domain.append(('state', '=', state))
        if technician:
            search_domain.append(('technician_name', '=', technician))

        service_schedules = service_obj.search(search_domain)

        # sheet.right_to_left()

        sheet.set_column(3, 3, 50)
        sheet.set_column(2, 2, 30)
        sheet.write(0, 2, 'Service Schedule Report: (From: {0} To: {1})'.format(
            datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y')), format0)
        sheet.write(2, 2, 'Created Date', format1)
        sheet.write(2, 3, 'Schedule No.', format1)
        sheet.write(2, 4, 'Service Date', format1)
        sheet.write(2, 5, 'Customer Name', format1)
        sheet.write(2, 6, 'Mobile', format1)
        sheet.write(2, 7, 'Address', format1)
        sheet.write(2, 8, 'Product Name', format1)
        sheet.write(2, 9, 'Sold Date', format1)
        sheet.write(2, 10, 'Warranty Exp.', format1)
        sheet.write(2, 11, 'Free/ Paid', format1)
        sheet.write(2, 12, 'Technician Name', format1)
        sheet.write(2, 13, 'Service Status', format1)
        sheet.write(2, 14, 'Incomplete Reason', format1)
        sheet.write(2, 15, 'Customer Feedback', format1)
        sheet.write(2, 16, 'Customer Comment', format1)
        sheet.write(2, 17, 'Service Dept Comment', format1)
        # sheet.write(2, 13, 'Service Name', format1)
        row = 3
        col = 2

        """
        for ss in service_schedules:
            service_date = ss.service_date.strftime('%Y-%m-%d') if ss.service_date else ''
            sheet.write(row, col, service_date, format2)
            col += 1
            sheet.write(row, col, ss.customer.name, format2)
            col += 1
            delivery = ss.installation_address
            address = delivery.street + ", " if delivery.street else '' + \
                delivery.street2 + ", " if delivery.street2 else '' + \
                delivery.zip if delivery.zip else ''
            sheet.write(row, col, address, format2) 
            col += 1
            sheet.write(row, col, ss.customer.mobile_customer_type if ss.customer.mobile_customer_type else '', format2) 
            col += 1
            sheet.write(row, col, ss.payment_type, format2) 
            col += 1
            sheet.write(row, col, ss.service_type, format2) 
            col += 1
            product_names = ""
            for product in ss.ss_products:
                product_names += ", " + product.product.name if product_names else product.product.name 
            sheet.write(row, col, product_names, format2) 
            col += 1
            product_problem = "Motor Malfunction"+', ' if ss.product_problem1 else '' + \
                "Machine Makes Noise"+', ' if ss.product_problem2 else ''  + \
                "PP Got Dark/Black"+', ' if ss.product_problem3 else ''  + \
                "Water Clogged"+', ' if ss.product_problem4 else ''  + \
                "Water Leak"+', ' if ss.product_problem5 else ''  + \
                "Tasteless Water"+', ' if ss.product_problem6 else ''  + \
                "Dirty Water"+', ' if ss.product_problem7 else ''  + \
                "Low Water Pressure"+', ' if ss.product_problem8 else '' + \
                "Bad Smelling Water"+', ' if ss.product_problem9 else '' + \
                "Filter Needs to be Change"+', ' if ss.product_problem10 else '' + \
                "Circuit Problem"+', ' if ss.product_problem11 else '' + \
                "Low Tank Pressure"+', ' if ss.product_problem12 else '' + \
                "Excess Wastage Water"+', ' if ss.product_problem13 else '' + \
                "Address Changing" if ss.product_problem14 else ''

            sheet.write(row, col, product_problem, format2) 
            col += 1
            sheet.write(row, col, ss.customer_remark if ss.customer_remark else '', format2) 
            col += 1
            sheet.write(row, col, ss.technician_name.name if ss.technician_name else '', format2) 
            col += 1
            sheet.write(row, col, ss.service_detail if ss.service_detail else '', format2)
            col += 1
            sheet.write(row, col, '', format2) 
            col += 1
            # sheet.write(row, col, ss.name, format2)
            # col += 1
            
            row += 1
            col -= 12
        """

        for schedule in service_schedules:
            address = ''
            product_names = ''
            product_problem = ''

            # preparing address
            delivery = schedule.installation_address
            address = delivery.street + ", " if delivery.street else '' + \
                                                                     delivery.street2 + ", " if delivery.street2 else '' + \
                                                                                                                      delivery.zip if delivery.zip else ''

            if address and address.endswith(', '):
                address = address[:-2]

            # preparing product problem
            product_problem += "Motor Malfunction" + ', ' if schedule.product_problem1 else ''
            product_problem += "Machine Makes Noise" + ', ' if schedule.product_problem2 else ''
            product_problem += "PP Got Dark/Black" + ', ' if schedule.product_problem3 else ''
            product_problem += "Water Clogged" + ', ' if schedule.product_problem4 else ''
            product_problem += "Water Leak" + ', ' if schedule.product_problem5 else ''
            product_problem += "Tasteless Water" + ', ' if schedule.product_problem6 else ''
            product_problem += "Dirty Water" + ', ' if schedule.product_problem7 else ''
            product_problem += "Low Water Pressure" + ', ' if schedule.product_problem8 else ''
            product_problem += "Bad Smelling Water" + ', ' if schedule.product_problem9 else ''
            product_problem += "Filter Needs to be Change" + ', ' if schedule.product_problem10 else ''
            product_problem += "Circuit Problem" + ', ' if schedule.product_problem11 else ''
            product_problem += "Low Tank Pressure" + ', ' if schedule.product_problem12 else ''
            product_problem += "Excess Wastage Water" + ', ' if schedule.product_problem13 else ''
            product_problem += "Address Changing" if schedule.product_problem14 else ''

            if product_problem and product_problem.endswith(', '):
                product_problem = product_problem[:-2]

            # preparing product name
            for product in schedule.ss_products:
                product_names += str(product.product.name) + ", " if product.product else ''

            if product_names and product_names.endswith(', '):
                product_names = product_names[:-2]

            if not product_names:
                product_names = ''

            warranty_expiry_date = ''
            if schedule.order_no and schedule.order_no.warranty_expiry_date:
                warranty_expiry_date = schedule.order_no.warranty_expiry_date.strftime('%Y-%m-%d')
            else:
                warranty_expiry_date = None

            # prepare feedback
            feedback_obj = self.env['customer.feedback'].sudo()
            feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

            schedule_state = ''
            if schedule.state == 'confirm':
                schedule_state = "Confirm"
            elif schedule.state == 'done':
                schedule_state = "Completed"
            else:
                schedule_state = str(schedule.state).title()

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
            sheet.write(row, col, address, format2)
            col += 1
            sheet.write(row, col, product_names, format2)
            col += 1
            sheet.write(row, col, schedule.order_no.date_order.strftime('%d-%b-%Y') if schedule.order_no else '',
                        format2)
            col += 1
            sheet.write(row, col, warranty_expiry_date, format2)
            col += 1
            sheet.write(row, col, str(schedule.payment_type).title(), format2)
            col += 1
            sheet.write(row, col, schedule.technician_name.name if schedule.technician_name.name else '', format2)
            col += 1
            sheet.write(row, col, schedule_state, format2)
            col += 1
            sheet.write(row, col, " ".join(
                str(schedule.incomplete_reason).split("_")).title() if schedule.incomplete_reason else '', format2)
            col += 1
            sheet.write(row, col, feedback.rating if feedback else '', format2)
            col += 1
            sheet.write(row, col, feedback.comment if feedback else '', format2)
            col += 1
            sheet.write(row, col, feedback.comment_from_service if feedback else '', format2)
            col += 1

            row += 1
            col -= 16
