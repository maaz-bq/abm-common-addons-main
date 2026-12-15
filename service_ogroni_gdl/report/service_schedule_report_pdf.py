import datetime
from odoo import fields, models, _


class ServiceScheduleReportPdf(models.Model):
    _name = "service.schedule.report.pdf"
    _description = "Service Schedule Report PDF"

    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    technician = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
    state = fields.Selection([
        ('all', 'All'),
        ('pending', 'Pending'),
        ('confirm', 'Confirm'),
        ('incomplete', 'Incomplete'),
        ('done', 'Complete'),
        ('cancel', 'Cancelled'),
    ], string='Status', copy=False, index=True, default='all')

    def service_schedule_report_pdf(self):

        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        state = self._context.get('state', None)
        technician = self._context.get('technician', None)

        service_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date)]

        """
        if from_date and to_date:
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search([])
        
        if state == 'all':
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search(['&', '&', ('service_date', ">=", from_date), ('service_date', "<=", to_date), ('state', '=', state)])
        """

        if state != 'all':
            # search_domain.append('&')
            search_domain.append(('state', '=', state))
        if technician:
            # search_domain.append('&')
            search_domain.append(('technician_name', '=', technician))

        service_schedules = service_obj.search(search_domain)
        service_list = []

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

            # technician and co-technician
            technicians = schedule.technician_name.name if schedule.technician_name else None
            if schedule.co_technician:
                if technicians:
                    technicians += ", " + str(schedule.co_technician)
                else:
                    technicians = "-, " + str(schedule.co_technician)
                    
            vals = {
                'service_create_date': schedule.create_date.strftime('%d-%b-%Y %H:%M:%S'),
                'service_date': schedule.service_date.strftime('%d-%b-%Y') if schedule.service_date else None,
                'service_no': schedule.name,
                'customer_name': schedule.customer.name if schedule.customer.name else None,
                'customer_mobile': schedule.customer.mobile,
                'address': address,
                'product_name': product_names,
                'sold_date': schedule.order_no.date_order.strftime('%d-%b-%Y') if schedule.order_no else None,
                'mobile_customer_type': schedule.customer.mobile_customer_type if schedule.customer.mobile_customer_type else None,
                # 'payment_type': schedule.payment_type if schedule.payment_type else None,
                'service_type': schedule.service_type if schedule.service_type else None,
                'warranty_exp': warranty_expiry_date,
                'payment_type': str(schedule.payment_type).title(),
                'product_problem': product_problem,
                'customer_remark': schedule.customer_remark if schedule.customer_remark else None,
                'technician_name': technicians,
                'service_detail': schedule.service_detail if schedule.service_detail else None,
                'service_status': schedule.state,
                'incomplete_reason': " ".join(
                    str(schedule.incomplete_reason).split("_")).title() if schedule.incomplete_reason else None,
                'customer_feedback': feedback.rating if feedback else None,
                'customer_comment': feedback.comment if feedback else None,
                'service_dept_comment': feedback.comment_from_service if feedback else None,
            }
            service_list.append(vals)
        search_status = ''
        if state == 'confirm':
            search_status = 'Confirm'
        elif state == 'done':
            search_status = 'Complete'
        else:
            search_status = state.title()
        data = {
            'model': 'service.schedule',
            'form': self.read()[0],
            'ss': service_list,
            'state': state,
            'status': search_status,
            'from_date': datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y')
        }

        # return True
        return self.env.ref('service_ogroni_gdl.service_schedule_report_pdf_tmpl').with_context(
            landscape=True).report_action(self, data=data)

    def service_schedule_report_excel(self):

        technician = self._context.get('technician', None)

        data = {
            'from_date': self._context.get('from_date'),
            'to_date': self._context.get('to_date'),
            'state': self._context.get('state')
        }

        if technician:
            data['technician'] = technician

        return self.env.ref('service_ogroni_gdl.report_ss_xlsx').with_context().report_action(self, data=data)
