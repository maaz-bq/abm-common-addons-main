import datetime

from odoo import fields, models, _


class PendingServiceScheduleReportPdf(models.Model):
    _name = "pending.service.schedule.report.pdf"
    _description = "Pending Service Schedule Report PDF"

    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')

    def pending_service_schedule_report_pdf(self):

        # from_date = self._context.get('from_date', None)
        # to_date = self._context.get('to_date', None)

        to_date = datetime.datetime.now().strftime('%Y-%m-%d')

        service_obj = self.env['service.schedule'].sudo()
        """
        if from_date and to_date:
            service_schedules = service_obj.search(['&', ('service_date', ">=", from_date), ('service_date', "<=", to_date)])
        else:
            service_schedules = service_obj.search([])
        """

        service_schedules = service_obj.search(['&', ('state', "=", 'pending'), ('service_date', "<", to_date)])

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

            vals = {
                'schedule_no': schedule.name,
                'service_date': schedule.service_date,
                'service_create_date': schedule.create_date,
                'next_service_date': next_service_date,
                'technician_name': schedule.technician_name.name if schedule.technician_name.name else None,
                'service_zone': schedule.gdl_zone.name if schedule.gdl_zone else None,
                'product_name': product_names,
                'required_parts_name_and_qty': required_parts_name_and_qty if required_parts_name_and_qty else None,
                'last_service_date': last_service_date,
                'sold_date': schedule.order_no.date_order.strftime('%Y-%m-%d') if schedule.order_no else None,
                'warranty_exp': warranty_expiry_date,
                'customer_name': schedule.customer.name if schedule.customer.name else None,
                'customer_mobile': schedule.customer.mobile,
                'address': address,
                'alternative_contact': schedule.customer.secondary_mobile,
                'payment_type': str(schedule.payment_type).title(),

            }
            service_list.append(vals)

        data = {
            'model': 'service.schedule',
            'form': self.read()[0],
            'ss': service_list
        }

        return self.env.ref('service_ogroni_gdl.pending_service_schedule_report_pdf_tmpl').with_context(
            landscape=True).report_action(self, data=data)
