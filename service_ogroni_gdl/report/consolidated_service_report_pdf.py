import datetime
from odoo import fields, models, _, api
from odoo.exceptions import ValidationError
try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class ConsolidatedServiceReportPdf(models.Model):
    _name = "consolidated.service.report.pdf"
    _description = "Consolidated Service Report PDF"

    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    technician = fields.Many2one('hr.employee', string='Technician Name', readonly=False)
    rating = fields.Selection([
        ('all', 'All'),
        ('1', 'Poor'),
        ('2', 'Moderate'),
        ('3', 'Satisfied'),
    ], string='Customer Rating', copy=False, index=True, default='all')
    file_data = fields.Binary('Consolidated Service Report')

    @api.constrains('from_date', 'to_date')
    def date_constrains(self):
        if self.to_date < self.from_date:
            raise ValidationError(_('From date cannot be less than the to date.'))

    def consolidated_service_report_pdf(self):

        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        technician = self._context.get('technician', None)
        # rating = self._context.get('rating', None)

        schedule_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date)]

        """
        if from_date and to_date:
            feedbacks = feedback_obj.search(['&', ('create_date', ">=", from_date), ('create_date', "<=", to_date)])
        else:
            feedbacks = feedback_obj.search([])
        """
        if technician:
            search_domain.append(('technician_name', '=', technician))
        # if rating != 'all':
        #    search_domain.append(('rating', '=', rating))

        schedules = schedule_obj.search(search_domain)
        schedule_list = []

        schedule_as_technician = dict()
        gtotal_assigned_service = 0
        gtotal_provided_service = 0
        gtotal_rescheduled = 0
        gtotal_install = 0
        gtotal_free = 0
        gtotal_paid = 0
        gtotal_out = 0
        gtotal_return = 0
        gtotal_actual_sale = 0
        gtotal_satisfied = 0
        gtotal_modarate = 0
        gtotal_poor = 0
        gtotal_discount = 0

        for schedule in schedules:

            discount_sale = 0.0

            if schedule.technician_name.id in schedule_as_technician:

                rescheduled_service = 0
                if schedule.state == 'rescheduled':
                    rescheduled_service += 1

                # service dates
                service_date = 'None'
                if schedule.service_date:
                    service_date = schedule.service_date.strftime('%Y-%m-%d')

                # zones
                zone = 'None'
                if schedule.gdl_zone:
                    zone = schedule.gdl_zone.name

                # assigned_service_no
                # assigned_service = 'None'
                # if feedback.ss_no:
                assigned_service = schedule.name

                # required_parts_name_and_qty
                required_parts = 'None'
                parts_name = 'None'
                # if feedback.ss_no:
                parts_qty = ''
                # print(schedule.schedule_line)
                for parts in schedule.schedule_line:
                    parts_qty = str(parts.name.name) + ": " + str(parts.quantity) + ", "
                    parts_name = str(parts.name.name)

                required_parts = parts_qty if parts_qty == '' else 'None'

                # no_of_provided_service
                provided_service = 0
                if schedule.state == 'done':
                    provided_service += 1

                # total_out and total_return
                total_out_amount = 0
                total_return_amount = 0

                # if feedback.ss_no:
                # so = schedule.order_no if schedule.order_no else schedule.independent_order_sc

                """
                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out_amount += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return_amount += invoice.amount_total
                """

                so = None
                if schedule.independent_order_sc:
                    so = schedule.independent_order_sc
                else:
                    so_obj = self.env['sale.order'].sudo()
                    service_order = so_obj.search(
                        ['&', ('so_for', '=', 'service_order'), ('reference_ss', '=', schedule.id)])
                    if service_order:
                        so = service_order

                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out_amount += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return_amount += invoice.amount_total

                        for inv_line in invoice.invoice_line_ids:
                            if inv_line.product_id.name == "Sales Discount":
                                discount_sale += (inv_line.price_unit * inv_line.quantity)
                                total_return_amount -= discount_sale
                # actual_sale
                actual_sale_amount = total_out_amount - total_return_amount - discount_sale

                # free
                free_service = 0
                if schedule.payment_type == 'free':
                    free_service = 1

                # paid
                paid_service = 0
                if schedule.payment_type == 'paid':
                    paid_service = 1

                # no of total intallation product
                total_install = 0
                total_install = no_of_assigned_service - (provided_service + rescheduled_service)

                # prepare feedback
                feedback_obj = self.env['customer.feedback'].sudo()
                feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

                schedule_as_technician[schedule.technician_name.id]['date'].append(service_date)
                schedule_as_technician[schedule.technician_name.id]['zone'].append(zone)
                schedule_as_technician[schedule.technician_name.id]['assigned_service_no'].append(assigned_service)
                schedule_as_technician[schedule.technician_name.id]['required_parts_name_and_qty'].append(
                    required_parts)
                schedule_as_technician[schedule.technician_name.id]['provided_service_no'].append(
                    schedule.name if schedule else 'None')
                schedule_as_technician[schedule.technician_name.id]['three_stars_no'] = \
                schedule_as_technician[schedule.technician_name.id]['three_stars_no'] + 1 if feedback.rating == '3' else \
                schedule_as_technician[schedule.technician_name.id]['three_stars_no'] + 0
                schedule_as_technician[schedule.technician_name.id]['two_stars_no'] = \
                schedule_as_technician[schedule.technician_name.id]['two_stars_no'] + 1 if feedback.rating == '2' else \
                schedule_as_technician[schedule.technician_name.id]['two_stars_no'] + 0
                schedule_as_technician[schedule.technician_name.id]['one_stars_no'] = \
                schedule_as_technician[schedule.technician_name.id]['one_stars_no'] + 1 if feedback.rating == '1' else \
                schedule_as_technician[schedule.technician_name.id]['one_stars_no'] + 0
                schedule_as_technician[schedule.technician_name.id]['no_of_assigned_service'] += 1
                schedule_as_technician[schedule.technician_name.id]['no_of_rescheduled_service'] += rescheduled_service
                schedule_as_technician[schedule.technician_name.id]['total_install'] += total_install
                schedule_as_technician[schedule.technician_name.id]['no_of_provided_service'] += provided_service
                schedule_as_technician[schedule.technician_name.id]['total_out'] += total_out_amount
                schedule_as_technician[schedule.technician_name.id]['total_return'] += total_return_amount
                schedule_as_technician[schedule.technician_name.id]['actual_sale'] += actual_sale_amount
                schedule_as_technician[schedule.technician_name.id]['free'] += free_service
                schedule_as_technician[schedule.technician_name.id]['paid'] += paid_service
                schedule_as_technician[schedule.technician_name.id]['discount_sale'] += discount_sale

            else:
                service_dates = list()
                zones = list()
                assigned_services = list()
                required_parts = list()
                provided_services = list()
                three_stars_no = 0
                two_stars_no = 0
                one_stars_no = 0
                no_of_assigned_service = 0
                no_of_rescheduled_service = 0
                total_install = 0
                no_of_provided_service = 0
                total_out = 0.0
                total_return = 0.0
                actual_sale = 0.0
                free = 0
                paid = 0

                # service dates
                if schedule.service_date:
                    service_dates.append(schedule.service_date.strftime('%Y-%m-%d'))
                else:
                    service_dates.append('None')

                # zones
                if schedule.gdl_zone:
                    zones.append(schedule.gdl_zone.name)
                else:
                    zones.append('None')

                # assigned_service_no
                # if feedback.ss_no:
                assigned_services.append(schedule.name)
                # else:
                #    assigned_services.append('None')

                # required_parts_name_and_qty
                # if feedback.ss_no:
                parts_name = 'None'
                parts_qty = ''

                for parts in schedule.schedule_line:
                    parts_qty = str(parts.name.name) + ": " + str(parts.quantity) + ", "

                required_parts.append(parts_qty)
                # else:
                #    required_parts.append('None')

                # provided_service_no
                # if feedback.ss_no:
                provided_services.append(schedule.name)

                # prepare feedback
                feedback_obj = self.env['customer.feedback'].sudo()
                feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

                # three_stars_no
                if feedback.rating == '3':
                    three_stars_no += 1

                # two_stars_no
                if feedback.rating == '2':
                    two_stars_no += 1

                # one_stars_no
                if feedback.rating == '1':
                    one_stars_no += 1

                # no_of_assigned_service
                # if feedback.ss_no:
                no_of_assigned_service += 1

                if schedule.state == 'rescheduled':
                    no_of_rescheduled_service += 1

                # no_of_provided_service
                if schedule.state == 'done':
                    no_of_provided_service += 1

                total_install = 0
                total_install = no_of_assigned_service - (no_of_provided_service + no_of_rescheduled_service)

                # total_out and total_return
                # if feedback.ss_no:
                """
                so = schedule.order_no if schedule.order_no else schedule.independent_order_sc
                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return += invoice.amount_total
                """

                so = None
                if schedule.independent_order_sc:
                    so = schedule.independent_order_sc
                else:
                    so_obj = self.env['sale.order'].sudo()
                    service_order = so_obj.search(
                        ['&', ('so_for', '=', 'service_order'), ('reference_ss', '=', schedule.id)])
                    if service_order:
                        so = service_order

                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return += invoice.amount_total

                        for inv_line in invoice.invoice_line_ids:
                            if inv_line.product_id.name == "Sales Discount":
                                discount_sale += (inv_line.price_unit * inv_line.quantity)
                                total_return -= discount_sale

                # actual_sale
                actual_sale = total_out - total_return - discount_sale

                # free
                if schedule.payment_type == 'free':
                    free += 1

                # paid
                if schedule.payment_type == 'paid':
                    paid += 1

                schedule_as_technician[schedule.technician_name.id] = {
                    'date': service_dates,
                    'technician_name': schedule.technician_name.name if schedule.technician_name else None,
                    'zone': zones,
                    'assigned_service_no': assigned_services,
                    'required_parts_name_and_qty': required_parts,
                    'provided_service_no': provided_services,
                    'three_stars_no': three_stars_no,
                    'two_stars_no': two_stars_no,
                    'one_stars_no': one_stars_no,
                    'no_of_assigned_service': no_of_assigned_service,
                    'no_of_rescheduled_service': no_of_rescheduled_service,
                    'total_install': total_install,
                    'no_of_provided_service': no_of_provided_service,
                    'total_out': total_out,
                    'total_return': total_return,
                    'actual_sale': actual_sale,
                    'free': free,
                    'paid': paid,
                    'discount_sale': discount_sale
                }
        for fb in schedule_as_technician:
            gtotal_assigned_service += schedule_as_technician[fb]['no_of_assigned_service']
            gtotal_provided_service += schedule_as_technician[fb]['no_of_provided_service']
            gtotal_rescheduled += schedule_as_technician[fb]['no_of_rescheduled_service']
            gtotal_install += schedule_as_technician[fb]['total_install']
            gtotal_free += schedule_as_technician[fb]['free']
            gtotal_paid += schedule_as_technician[fb]['paid']
            gtotal_out += schedule_as_technician[fb]['total_out']
            gtotal_return += schedule_as_technician[fb]['total_return']
            gtotal_actual_sale += schedule_as_technician[fb]['actual_sale']
            gtotal_satisfied += schedule_as_technician[fb]['three_stars_no']
            gtotal_modarate += schedule_as_technician[fb]['two_stars_no']
            gtotal_poor += schedule_as_technician[fb]['one_stars_no']
            gtotal_discount += schedule_as_technician[fb]['discount_sale']

            vals = {
                'date': ", ".join(schedule_as_technician[fb]['date']),
                'technician_name': schedule_as_technician[fb]['technician_name'],
                'zone': ", ".join(schedule_as_technician[fb]['zone']),
                'assigned_service_no': ", ".join(schedule_as_technician[fb]['assigned_service_no']),
                'required_parts_name_and_qty': ", ".join(schedule_as_technician[fb]['required_parts_name_and_qty']),
                'provided_service_no': ", ".join(schedule_as_technician[fb]['provided_service_no']),
                'three_stars_no': schedule_as_technician[fb]['three_stars_no'],
                'two_stars_no': schedule_as_technician[fb]['two_stars_no'],
                'one_stars_no': schedule_as_technician[fb]['one_stars_no'],
                'no_of_assigned_service': schedule_as_technician[fb]['no_of_assigned_service'],
                'no_of_provided_service': schedule_as_technician[fb]['no_of_provided_service'],
                'no_of_rescheduled_service': schedule_as_technician[fb]['no_of_rescheduled_service'],
                'total_install': schedule_as_technician[fb]['total_install'],
                'total_out': schedule_as_technician[fb]['total_out'],
                'total_return': schedule_as_technician[fb]['total_return'],
                'total_discount': schedule_as_technician[fb]['discount_sale'],
                'actual_sale': schedule_as_technician[fb]['actual_sale'],
                'free': schedule_as_technician[fb]['free'],
                'paid': schedule_as_technician[fb]['paid']
            }
            schedule_list.append(vals)

        # technician
        technician_name = None
        if technician:
            technician_name = self.env['hr.employee'].sudo().browse([technician]).name

        # customer_feedback
        """
        c_rating = None
        if rating == 'all':
            c_rating = 'All'
        elif rating == 1:
            c_rating = 'Poor'
        elif rating == 2:
            c_rating = 'Moderate'
        elif rating == 3:
            c_rating = 'Satisfied'
        """

        data = {
            'model': 'service.schedule',
            'form': self.read()[0],
            'ss': schedule_list,
            'from_date': datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            # 'rating': c_rating,
            'technician': technician_name,
            'gtotal_assigned_service': gtotal_assigned_service,
            'gtotal_rescheduled': gtotal_rescheduled,
            'gtotal_install': gtotal_install,
            'gtotal_free': gtotal_free,
            'gtotal_paid': gtotal_paid,
            'gtotal_out': gtotal_out,
            'gtotal_return': gtotal_return,
            'gtotal_actual_sale': gtotal_actual_sale,
            'gtotal_satisfied': gtotal_satisfied,
            'gtotal_modarate': gtotal_modarate,
            'gtotal_poor': gtotal_poor,
            'gtotal_discount': gtotal_discount,
        }

        return self.env.ref('service_ogroni_gdl.consolidated_service_report_pdf_tmpl').with_context(
            landscape=True).report_action(self, data=data)

    def consolidated_service_report_excel(self):

        technician = self._context.get('technician', None)

        data = {
            'from_date': self._context.get('from_date'),
            'to_date': self._context.get('to_date')
            # 'rating': self._context.get('rating')
        }

        if technician:
            data['technician'] = technician

        return self.env.ref('service_ogroni_gdl.report_feedback_xlsx').with_context().report_action(self, data=data)

    def new_consolidated_service_report_excel(self):
        from_date = self.from_date
        to_date = self.to_date
        technician = self.technician

        # get data from sql
        data = self.consolidated_service_report_sql(from_date, to_date, technician)
        #----------------- excel operation

        file_name = "Consolidated Service Report.xlsx"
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

        sheet = workbook.add_worksheet()
        #-----------------
        technician_name = technician.name or 'ALL'

        sheet.merge_range("A1:M2", 'Statement of Consolidated Service: (From: {0} To: {1})'.format(
            datetime.datetime.strptime(str(from_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            datetime.datetime.strptime(str(to_date), '%Y-%m-%d').strftime('%d-%b-%Y')), format0)
        sheet.merge_range("A3:M3", 'Technician: {0}'.format(technician_name), format0)

        sheet.write(3, 0, 'SL', format1)
        sheet.write(3, 1, 'TECHNICIAN NAME', format1)
        sheet.write(3, 2, 'NO. OF ASSIGNED SERVICE', format1)
        sheet.write(3, 3, 'NO. OF PROVIDED SERVICE', format1)
        sheet.write(3, 4, 'FREE INSTALLATION', format1)
        sheet.write(3, 5, 'PAID INSTALLATION', format1)
        sheet.write(3, 6, 'FREE SERVICE', format1)
        sheet.write(3, 7, 'PAID SERVICE', format1)
        sheet.write(3, 8, 'OUT (BDT)', format1)
        sheet.write(3, 9, 'RETURN (BDT)', format1)
        sheet.write(3, 10, 'DISCOUNT (BDT)', format1)
        sheet.write(3, 11, 'RESCHEDULED', format1)
        sheet.write(3, 12, 'ACTUAL SALES (BDT)', format1)
        sheet.write(3, 13, 'FEEDBACK: SATISFIED', format1)
        sheet.write(3, 14, 'FEEDBACK: MODERATE', format1)
        sheet.write(3, 15, 'FEEDBACK: POOR', format1)

        row = 4
        col = 0
        sl_no = 1

        total_assigned_service = 0
        total_service_count = 0
        total_free_inst = 0
        total_paid_inst = 0
        total_free_serv = 0
        total_paid_serv = 0
        total_reschedule_count = 0
        total_out_amt = 0
        total_actual_amt = 0
        total_return_amt = 0
        total_discount_amt = 0
        total_fb_satisfy = 0
        total_fb_mod = 0
        total_fb_poor = 0

        for line in data['csr']:
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['technician_name'], format5)
            col = col + 1
            sheet.write(row, col, line['assigned_service'], format5)
            total_assigned_service += line['assigned_service']
            col = col + 1

            sheet.write(row, col, line['service_count'], format5)
            total_service_count += line['service_count']

            col = col + 1
            sheet.write(row, col, line['free_inst'], format5)
            total_free_inst += line['free_inst']

            col = col + 1
            sheet.write(row, col, line['paid_inst'], format5)
            total_paid_inst += line['paid_inst']

            col = col + 1
            sheet.write(row, col, line['free_serv'], format5)
            total_free_serv += line['free_serv']

            col = col + 1
            sheet.write(row, col, line['paid_serv'], format5)
            total_paid_serv += line['paid_serv']

            col = col + 1
            sheet.write(row, col, line['out_amt'], format5)
            total_out_amt += line['out_amt']

            col = col + 1
            sheet.write(row, col, line['return_amt'], format5)
            total_return_amt += line['return_amt']

            col = col + 1
            sheet.write(row, col, line['discount_amt'], format5)
            total_discount_amt += line['discount_amt']

            col = col + 1
            sheet.write(row, col, line['reschedule_count'], format5)
            total_reschedule_count += line['reschedule_count']

            col = col + 1
            sheet.write(row, col, line['actual_amt'], format5)
            total_actual_amt += line['actual_amt']

            col = col + 1
            sheet.write(row, col, line['fb_satisfy'], format5)
            total_fb_satisfy += line['fb_satisfy']

            col = col + 1
            sheet.write(row, col, line['fb_mod'], format5)
            total_fb_mod += line['fb_mod']

            col = col + 1
            sheet.write(row, col, line['fb_poor'], format5)
            total_fb_poor += line['fb_poor']

            row = row + 1
            sl_no = sl_no + 1
            col = 0
        #-----------------

        col = col + 1
        sheet.merge_range(row,0, row,col, "Grand Total:", format5)

        col = col + 1
        sheet.write(row, col, total_assigned_service, format5)
        col = col + 1
        sheet.write(row, col, total_service_count, format5)
        col = col + 1
        sheet.write(row, col, total_free_inst, format5)
        col = col + 1
        sheet.write(row, col, total_paid_inst, format5)
        col = col + 1
        sheet.write(row, col, total_free_serv, format5)
        col = col + 1
        sheet.write(row, col, total_paid_serv, format5)
        col = col + 1
        sheet.write(row, col, total_out_amt, format5)
        col = col + 1
        sheet.write(row, col, total_return_amt, format5)
        col = col + 1
        sheet.write(row, col, total_discount_amt, format5)
        col = col + 1
        sheet.write(row, col, total_reschedule_count, format5)
        col = col + 1
        sheet.write(row, col, total_actual_amt, format5)
        col = col + 1
        sheet.write(row, col, total_fb_satisfy, format5)
        col = col + 1
        sheet.write(row, col, total_fb_mod, format5)
        col = col + 1
        sheet.write(row, col, total_fb_poor, format5)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Consolidated Service Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=consolidated.service.report.pdf&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def new_consolidated_service_report_pdf(self):
        from_date = self.from_date
        to_date = self.to_date
        technician = self.technician

        # get data from sql
        data = self.consolidated_service_report_sql(from_date, to_date, technician)
        return self.env.ref(
            'service_ogroni_gdl.consolidated_service_report_pdf_tmpl_id').with_context(landscape=True).report_action(self,
                                                                                                                  data=data)

    def consolidated_service_report_sql(self, from_date, to_date, technician):
        technician_filter = ""

        if technician:
            technician_filter = "WHERE tbl1.technician_name = %s" % technician.id

        data_sql = """
                    SELECT tbl1.technician_name AS technician_id, hre.name AS technician_name, COALESCE(tbl1.assigned_service, 0) AS assigned_service, COALESCE(tbl1.service_count, 0) AS service_count, COALESCE(tbl4.free_inst, 0) AS free_inst, COALESCE(tbl4.paid_inst, 0) AS paid_inst, COALESCE(tbl4.free_serv, 0) AS free_serv, COALESCE(tbl4.paid_serv, 0) AS paid_serv, COALESCE(tbl1.reschedule_count, 0) AS reschedule_count,
                    -- COALESCE(tbl2.out_amt, 0) AS out_amt, 
                    (COALESCE(tbl2.out_amt, 0) + COALESCE(tbl3.discount_amt, 0)) AS out_amt,                    
                    COALESCE(tbl5.fb_satisfy, 0) AS fb_satisfy, 
                    COALESCE(tbl5.fb_mod, 0) AS fb_mod, COALESCE(tbl5.fb_poor, 0) AS fb_poor, 
                    COALESCE(tbl2.actual_amt, 0) AS actual_amt, 
                    COALESCE(tbl2.return_amt, 0) AS return_amt, 
                    COALESCE(tbl3.discount_amt, 0) AS discount_amt
                    FROM (
                        SELECT ss.technician_name,
                        SUM(CASE WHEN ss.technician_name IS NOT NULL AND ss.state IN ('confirm', 'done', 'rescheduled', 'incomplete') THEN 1 ELSE 0 END) AS assigned_service,
                        SUM(CASE WHEN ss.state IN ('confirm', 'done') THEN 1 ELSE 0 END) AS service_count,
                        --SUM(CASE WHEN so.state = 'done' THEN COALESCE(so.amount_total, 0) ELSE 0 END) AS out_amt,
                        SUM(CASE WHEN ss.state IN ('rescheduled', 'incomplete', 'cancel') THEN 1 ELSE 0 END) AS reschedule_count
                        FROM service_schedule ss
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}'
                        GROUP BY ss.technician_name
                    ) tbl1
                    LEFT JOIN hr_employee hre ON hre.id = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name, 
                        SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS out_amt,
                        SUM(CASE WHEN amv.type in ('out_invoice', 'out_refund') THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS actual_amt,
                        SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE((-1) * amv.amount_total_signed, 0) ELSE 0 END) AS return_amt
                        FROM service_schedule ss
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        LEFT JOIN account_move amv ON amv.order_id = so.id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}' AND amv.state = 'posted'
                        GROUP BY ss.technician_name
                    ) tbl2 ON tbl2.technician_name = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name, 
                        SUM(CASE WHEN pt.free_paid_type = 'discount' THEN COALESCE((-1) * amvl.price_total, 0) ELSE 0 END) AS discount_amt
                        FROM service_schedule ss
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        LEFT JOIN account_move amv ON amv.order_id = so.id
                        LEFT JOIN account_move_line amvl ON amvl.move_id = amv.id
                        LEFT JOIN product_product pp ON pp.id = amvl.product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}' AND amv.state = 'posted'
                        GROUP BY ss.technician_name
                    ) tbl3 ON tbl3.technician_name = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'free_inst' THEN 1 ELSE 0 END) AS free_inst,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'paid_inst' THEN 1 ELSE 0 END) AS paid_inst,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'free_service' THEN 1 ELSE 0 END) AS free_serv,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'paid_service' THEN 1 ELSE 0 END) AS paid_serv
                        FROM service_schedule ss
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        LEFT JOIN sale_order_line sol ON sol.order_id = so.id
                        LEFT JOIN product_product pp ON pp.id = sol.product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}'
                        GROUP BY ss.technician_name
                    ) tbl4 ON tbl4.technician_name = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name,
                        SUM(CASE WHEN DATE(cf.create_date) BETWEEN '{0}' AND '{1}' AND rating = '3' THEN 1 ELSE 0 END) AS fb_satisfy,
                        SUM(CASE WHEN DATE(cf.create_date) BETWEEN '{0}' AND '{1}' AND rating = '2' THEN 1 ELSE 0 END) AS fb_mod,
                        SUM(CASE WHEN DATE(cf.create_date) BETWEEN '{0}' AND '{1}' AND rating = '1' THEN 1 ELSE 0 END) AS fb_poor
                        FROM service_schedule ss
                        LEFT JOIN customer_feedback cf ON cf.ss_no = ss.id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}'
                        GROUP BY ss.technician_name
                    ) tbl5 ON tbl5.technician_name = tbl1.technician_name
                    {2}
                    """.format(from_date, to_date, technician_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data = {
            'model': "consolidated.service.report.pdf",
            'form': self.read()[0],
            'csr': data_res,
        }
        return data


    # 26/03/2023 old create
    def old_consolidated_service_report_sql(self, from_date, to_date, technician):
        technician_filter = ""

        if technician:
            technician_filter = "WHERE tbl1.technician_name = %s" % technician.id

        data_sql = """
                    SELECT tbl1.technician_name AS technician_id, hre.name AS technician_name, COALESCE(tbl1.assigned_service, 0) AS assigned_service, COALESCE(tbl1.service_count, 0) AS service_count, COALESCE(tbl4.free_inst, 0) AS free_inst, COALESCE(tbl4.paid_inst, 0) AS paid_inst, COALESCE(tbl4.free_serv, 0) AS free_serv, COALESCE(tbl4.paid_serv, 0) AS paid_serv, COALESCE(tbl1.reschedule_count, 0) AS reschedule_count,
                    COALESCE(tbl1.out_amt, 0) AS out_amt, COALESCE(tbl5.fb_satisfy, 0) AS fb_satisfy, COALESCE(tbl5.fb_mod, 0) AS fb_mod, COALESCE(tbl5.fb_poor, 0) AS fb_poor, COALESCE(tbl2.actual_amt, 0) AS actual_amt, COALESCE(tbl2.return_amt, 0) AS return_amt, COALESCE(tbl3.discount_amt, 0) AS discount_amt
                    FROM (
                        SELECT ss.technician_name,
                        SUM(CASE WHEN ss.technician_name IS NOT NULL AND ss.state IN ('confirm', 'done', 'rescheduled', 'incomplete') THEN 1 ELSE 0 END) AS assigned_service,
                        SUM(CASE WHEN ss.state IN ('confirm', 'done') THEN 1 ELSE 0 END) AS service_count,
                        SUM(CASE WHEN so.state = 'done' THEN COALESCE(so.amount_total, 0) ELSE 0 END) AS out_amt,
                        SUM(CASE WHEN ss.state IN ('rescheduled', 'incomplete', 'cancel') THEN 1 ELSE 0 END) AS reschedule_count
                        FROM service_schedule ss
                        --LEFT JOIN sale_order so ON so.id = ss.independent_order_sc
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}'
                        GROUP BY ss.technician_name
                    ) tbl1
                    LEFT JOIN hr_employee hre ON hre.id = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name, 
                        SUM(CASE WHEN amv.type in ('out_invoice', 'out_refund') THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS actual_amt,
                        SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE((-1) * amv.amount_total_signed, 0) ELSE 0 END) AS return_amt
                        FROM service_schedule ss
                        --LEFT JOIN sale_order so ON so.id = ss.independent_order_sc
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        LEFT JOIN account_move amv ON amv.order_id = so.id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}' AND amv.state = 'posted'
                        GROUP BY ss.technician_name
                    ) tbl2 ON tbl2.technician_name = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name, 
                        SUM(CASE WHEN pt.free_paid_type = 'discount' THEN COALESCE((-1) * amvl.price_total, 0) ELSE 0 END) AS discount_amt
                        FROM service_schedule ss
                        --LEFT JOIN sale_order so ON so.id = ss.independent_order_sc
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        LEFT JOIN account_move amv ON amv.order_id = so.id
                        LEFT JOIN account_move_line amvl ON amvl.move_id = amv.id
                        LEFT JOIN product_product pp ON pp.id = amvl.product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}' AND amv.state = 'posted'
                        GROUP BY ss.technician_name
                    ) tbl3 ON tbl3.technician_name = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'free_inst' THEN 1 ELSE 0 END) AS free_inst,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'paid_inst' THEN 1 ELSE 0 END) AS paid_inst,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'free_service' THEN 1 ELSE 0 END) AS free_serv,
                        SUM(CASE WHEN so.state = 'done' AND pt.free_paid_type = 'paid_service' THEN 1 ELSE 0 END) AS paid_serv
                        FROM service_schedule ss
                        --LEFT JOIN sale_order so ON so.id = ss.independent_order_sc
                        LEFT JOIN sale_order so ON so.reference_ss = ss.id
                        LEFT JOIN sale_order_line sol ON sol.order_id = so.id
                        LEFT JOIN product_product pp ON pp.id = sol.product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}'
                        GROUP BY ss.technician_name
                    ) tbl4 ON tbl4.technician_name = tbl1.technician_name
                    LEFT JOIN (
                        SELECT ss.technician_name,
                        SUM(CASE WHEN DATE(cf.create_date) BETWEEN '{0}' AND '{1}' AND rating = '3' THEN 1 ELSE 0 END) AS fb_satisfy,
                        SUM(CASE WHEN DATE(cf.create_date) BETWEEN '{0}' AND '{1}' AND rating = '2' THEN 1 ELSE 0 END) AS fb_mod,
                        SUM(CASE WHEN DATE(cf.create_date) BETWEEN '{0}' AND '{1}' AND rating = '1' THEN 1 ELSE 0 END) AS fb_poor
                        FROM service_schedule ss
                        LEFT JOIN customer_feedback cf ON cf.ss_no = ss.id
                        WHERE ss.service_date BETWEEN '{0}' AND '{1}'
                        GROUP BY ss.technician_name
                    ) tbl5 ON tbl5.technician_name = tbl1.technician_name
                    {2}
                    """.format(from_date, to_date, technician_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data = {
            'model': "consolidated.service.report.pdf",
            'form': self.read()[0],
            'csr': data_res,
        }
        return data

class ConsolidatedScheduleReportXlsx(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.report_print_feedback'
    _description = 'Consolidated Schedule Feedback Excel Report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        format0 = workbook.add_format({'font_size': 18, 'align': 'vcenter', 'bold': True})
        format1 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format2 = workbook.add_format({'font_size': 12, 'align': 'vcenter', })
        sheet = workbook.add_worksheet('Consolidated Service')
        """
        print(data)
        {'context': {'tz': 'Asia/Dhaka', 'uid': 2, 'allowed_company_ids': [1], 'active_model': 'service.schedule', 'active_domain': [], 'from_date': '2020-10-06', 'to_date': '2020-10-19', 'active_id': 16, 'active_ids': [53]}, 'data': '["/report/xlsx/service_ogroni_gdl.report_print_ss?options=%7B%22from_date%22%3A%222020-10-06%22%2C%22to_date%22%3A%222020-10-19%22%7D&context=%7B%22lang%22%3A%22en_US%22%2C%22tz%22%3A%22Asia%2FDhaka%22%2C%22uid%22%3A2%2C%22allowed_company_ids%22%3A%5B1%5D%2C%22active_model%22%3A%22service.schedule%22%2C%22active_domain%22%3A%5B%5D%2C%22from_date%22%3A%222020-10-06%22%2C%22to_date%22%3A%222020-10-19%22%2C%22active_id%22%3A16%2C%22active_ids%22%3A%5B53%5D%7D","xlsx"]', 'token': 'dummy-because-api-expects-one', 'from_date': '2020-10-06', 'to_date': '2020-10-19'}
        """
        from_date = data.get('from_date', None)
        to_date = data.get('to_date', None)
        # rating = data.get('rating', None)
        technician = data.get('technician', None)

        # feedback_obj = self.env['customer.feedback'].sudo()
        # search_domain = [('create_date', ">=", from_date), ('create_date', "<=", to_date)]
        schedule_obj = self.env['service.schedule'].sudo()
        search_domain = [('service_date', ">=", from_date), ('service_date', "<=", to_date)]

        if technician:
            search_domain.append(('technician_name', '=', technician))
        # if rating != 'all':
        #    search_domain.append(('rating', '=', rating))

        schedules = schedule_obj.search(search_domain)
        # technician
        technician_name = None
        if technician:
            technician_name = self.env['hr.employee'].sudo().browse([technician]).name

        # customer_feedback
        """
        c_rating = None
        if rating == 'all':
            c_rating = 'All'
        elif rating == 1:
            c_rating = 'Poor'
        elif rating == 2:
            c_rating = 'Moderate'
        elif rating == 3:
            c_rating = 'Satisfied'
        """
        feedback_list = []

        # sheet.right_to_left()
        sheet.set_column(3, 3, 50)
        sheet.set_column(2, 2, 30)
        sheet.write(0, 2, 'Statement of Consolidated Service: (From: {0} To: {1})'.format(
            datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y')), format0)
        sheet.write(2, 2, 'Technician Name', format1)
        sheet.write(2, 3, 'No. of Assigned Service', format1)
        sheet.write(2, 4, 'No. of Provided Service', format1)
        sheet.write(2, 5, 'Installation', format1)
        sheet.write(2, 6, 'Free', format1)
        sheet.write(2, 7, 'Paid', format1)
        sheet.write(2, 8, 'Out(BDT)', format1)
        sheet.write(2, 9, 'Return(BDT)', format1)
        sheet.write(2, 10, 'Discount(BDT)', format1)
        sheet.write(2, 11, 'Rescheduled', format1)
        sheet.write(2, 12, 'Actual Sales(BDT)', format1)
        sheet.write(2, 13, 'Feedback - Satisfied', format1)
        sheet.write(2, 14, 'Feedback - Moderate', format1)
        sheet.write(2, 15, 'Feedback - Poor', format1)
        # sheet.write(2, 13, 'Service Name', format1)
        row = 3
        col = 2

        schedule_as_technician = dict()

        for schedule in schedules:

            discount_sale = 0.0

            if schedule.technician_name.id in schedule_as_technician:

                # service dates
                service_date = 'None'
                if schedule.service_date:
                    service_date = schedule.service_date.strftime('%Y-%m-%d')

                # zones
                zone = 'None'
                if schedule.gdl_zone:
                    zone = schedule.gdl_zone.name

                # assigned_service_no
                # assigned_service = 'None'
                # if feedback.ss_no:
                assigned_service = schedule.name

                # required_parts_name_and_qty
                required_parts = 'None'
                # if feedback.ss_no:
                parts_qty = ''

                for parts in schedule.schedule_line:
                    parts_qty = str(parts.name.name) + ": " + str(parts.quantity) + ", "

                required_parts = parts_qty if parts_qty == '' else 'None'

                # no_of_provided_service
                provided_service = 0
                if schedule.state == 'done':
                    provided_service += 1

                rescheduled_service = 0
                if schedule.state == 'rescheduled':
                    rescheduled_service += 1

                # no of total intallation product
                total_install = 0
                total_install = no_of_assigned_service - (provided_service + rescheduled_service)

                # total_out and total_return
                total_out_amount = 0
                total_return_amount = 0
                # if feedback.ss_no:
                # so = schedule.order_no if schedule.order_no else schedule.independent_order_sc
                """
                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out_amount += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return_amount += invoice.amount_total
                """

                so = None
                if schedule.independent_order_sc:
                    so = schedule.independent_order_sc
                else:
                    so_obj = self.env['sale.order'].sudo()
                    service_order = so_obj.search(
                        ['&', ('so_for', '=', 'service_order'), ('reference_ss', '=', schedule.id)])
                    if service_order:
                        so = service_order

                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out_amount += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return_amount += invoice.amount_total

                        for inv_line in invoice.invoice_line_ids:
                            if inv_line.product_id.name == "Sales Discount":
                                discount_sale += (inv_line.price_unit * inv_line.quantity)
                                total_return_amount -= discount_sale
                # actual_sale
                actual_sale_amount = total_out_amount - total_return_amount - discount_sale

                # free
                free_service = 0
                if schedule.payment_type == 'free':
                    free_service = 1

                # paid
                paid_service = 0
                if schedule.payment_type == 'paid':
                    paid_service = 1

                # prepare feedback
                feedback_obj = self.env['customer.feedback'].sudo()
                feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

                schedule_as_technician[schedule.technician_name.id]['date'].append(service_date)
                schedule_as_technician[schedule.technician_name.id]['zone'].append(zone)
                schedule_as_technician[schedule.technician_name.id]['assigned_service_no'].append(assigned_service)
                schedule_as_technician[schedule.technician_name.id]['required_parts_name_and_qty'].append(
                    required_parts)
                schedule_as_technician[schedule.technician_name.id]['provided_service_no'].append(
                    schedule.name if schedule else 'None')
                schedule_as_technician[schedule.technician_name.id]['three_stars_no'] = \
                    schedule_as_technician[schedule.technician_name.id][
                        'three_stars_no'] + 1 if feedback.rating == '3' else \
                        schedule_as_technician[schedule.technician_name.id]['three_stars_no'] + 0
                schedule_as_technician[schedule.technician_name.id]['two_stars_no'] = \
                    schedule_as_technician[schedule.technician_name.id][
                        'two_stars_no'] + 1 if feedback.rating == '2' else \
                        schedule_as_technician[schedule.technician_name.id]['two_stars_no'] + 0
                schedule_as_technician[schedule.technician_name.id]['one_stars_no'] = \
                    schedule_as_technician[schedule.technician_name.id][
                        'one_stars_no'] + 1 if feedback.rating == '1' else \
                        schedule_as_technician[schedule.technician_name.id]['one_stars_no'] + 0
                schedule_as_technician[schedule.technician_name.id]['no_of_assigned_service'] += 1
                schedule_as_technician[schedule.technician_name.id]['no_of_provided_service'] += provided_service
                schedule_as_technician[schedule.technician_name.id]['no_of_rescheduled_service'] += rescheduled_service
                schedule_as_technician[schedule.technician_name.id]['total_install'] += total_install
                schedule_as_technician[schedule.technician_name.id]['total_out'] += total_out_amount
                schedule_as_technician[schedule.technician_name.id]['total_return'] += total_return_amount
                schedule_as_technician[schedule.technician_name.id]['actual_sale'] += actual_sale_amount
                schedule_as_technician[schedule.technician_name.id]['free'] += free_service
                schedule_as_technician[schedule.technician_name.id]['paid'] += paid_service
                schedule_as_technician[schedule.technician_name.id]['discount_sale'] += discount_sale

            else:
                service_dates = list()
                zones = list()
                assigned_services = list()
                required_parts = list()
                provided_services = list()
                three_stars_no = 0
                two_stars_no = 0
                one_stars_no = 0
                no_of_assigned_service = 0
                no_of_provided_service = 0
                no_of_rescheduled_service = 0
                total_install = 0
                total_out = 0.0
                total_return = 0.0
                actual_sale = 0.0
                free = 0
                paid = 0

                # service dates
                if schedule.service_date:
                    service_dates.append(schedule.service_date.strftime('%Y-%m-%d'))
                else:
                    service_dates.append('None')

                # zones
                if schedule.gdl_zone:
                    zones.append(schedule.gdl_zone.name)
                else:
                    zones.append('None')

                # assigned_service_no
                # if feedback.ss_no:
                assigned_services.append(schedule.name)
                # else:
                #    assigned_services.append('None')

                # required_parts_name_and_qty
                # if feedback.ss_no:
                parts_qty = ''

                for parts in schedule.schedule_line:
                    parts_qty = str(parts.name.name) + ": " + str(parts.quantity) + ", "

                required_parts.append(parts_qty)
                # else:
                #     required_parts.append('None')

                # provided_service_no
                # if feedback.ss_no:
                provided_services.append(schedule.name)

                # prepare feedback
                feedback_obj = self.env['customer.feedback'].sudo()
                feedback = feedback_obj.search([('ss_no', '=', schedule.id)])

                # three_stars_no
                if feedback.rating == '3':
                    three_stars_no += 1

                # two_stars_no
                if feedback.rating == '2':
                    two_stars_no += 1

                # one_stars_no
                if feedback.rating == '1':
                    one_stars_no += 1

                # no_of_assigned_service
                # if feedback.ss_no:
                no_of_assigned_service += 1

                # no_of_provided_service
                if schedule.state == 'done':
                    no_of_provided_service += 1

                if schedule.state == 'rescheduled':
                    no_of_rescheduled_service += 1

                total_install = 0
                total_install = no_of_assigned_service - (no_of_provided_service + no_of_rescheduled_service)

                # total_out and total_return
                # if feedback.ss_no:
                """
                so = schedule.order_no if schedule.order_no else schedule.independent_order_sc
                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return += invoice.amount_total
                """
                so = None
                if schedule.independent_order_sc:
                    so = schedule.independent_order_sc
                else:
                    so_obj = self.env['sale.order'].sudo()
                    service_order = so_obj.search(
                        ['&', ('so_for', '=', 'service_order'), ('reference_ss', '=', schedule.id)])
                    if service_order:
                        so = service_order

                if so:
                    for invoice in so.invoice_ids:

                        # delivery
                        if invoice.type == "out_invoice":
                            total_out += invoice.amount_total
                        # return
                        elif invoice.type == "out_refund":
                            total_return += invoice.amount_total

                        for inv_line in invoice.invoice_line_ids:
                            if inv_line.product_id.name == "Sales Discount":
                                discount_sale += (inv_line.price_unit * inv_line.quantity)
                                total_return -= discount_sale
                # actual_sale
                actual_sale = total_out - total_return - discount_sale

                # free
                if schedule.payment_type == 'free':
                    free += 1

                # paid
                if schedule.payment_type == 'paid':
                    paid += 1

                schedule_as_technician[schedule.technician_name.id] = {
                    'date': service_dates,
                    'technician_name': schedule.technician_name.name,
                    'zone': zones,
                    'assigned_service_no': assigned_services,
                    'required_parts_name_and_qty': required_parts,
                    'provided_service_no': provided_services,
                    'three_stars_no': three_stars_no,
                    'two_stars_no': two_stars_no,
                    'one_stars_no': one_stars_no,
                    'no_of_assigned_service': no_of_assigned_service,
                    'no_of_provided_service': no_of_provided_service,
                    'no_of_rescheduled_service': no_of_rescheduled_service,
                    'total_install': total_install,
                    'total_out': total_out,
                    'total_return': total_return,
                    'actual_sale': actual_sale,
                    'free': free,
                    'paid': paid,
                    'discount_sale': discount_sale
                }

        for fb in schedule_as_technician:
            sheet.write(row, col, schedule_as_technician[fb]['technician_name'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['no_of_assigned_service'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['no_of_provided_service'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['total_install'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['free'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['paid'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['total_out'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['total_return'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['discount_sale'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['no_of_rescheduled_service'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['actual_sale'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['three_stars_no'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['two_stars_no'], format2)
            col += 1
            sheet.write(row, col, schedule_as_technician[fb]['one_stars_no'], format2)
            col += 1

            row += 1
            col -= 14
