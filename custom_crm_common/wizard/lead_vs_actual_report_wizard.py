from odoo import fields, models, api, _, exceptions
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime, timedelta
from itertools import groupby
import pytz

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class LeadVsActualReportWizard(models.TransientModel):
    _name = "lead.vs.actual.report.wizard"
    _description = "lead.vs.actual.report.wizard"

    file_data = fields.Binary('Lead vs Actual Report')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date', default=fields.Date.context_today)
    representative_id = fields.Many2one('hr.employee', string='Representative')

    @api.constrains('from_date', 'to_date')
    def date_constrains(self):
        if self.to_date < self.from_date:
            raise ValidationError(_('From date cannot be less than the to date.'))

    def lead_vs_actual_report_pdf(self):
        from_date = self.from_date
        to_date = self.to_date
        representative_id = self.representative_id

        # get data from sql
        data = self.lead_vs_actual_report_sql(from_date, to_date, representative_id)

        return self.env.ref(
            'custom_crm_common.lead_vs_actual_report_id').with_context(landscape=True).report_action(self,
                                                                                                     data=data)

    def lead_vs_actual_report_excel(self):
        from_date = self.from_date
        to_date = self.to_date
        representative_id = self.representative_id

        # get data from sql
        data = self.lead_vs_actual_report_sql(from_date, to_date, representative_id)

        file_name = "Lead VS Actual.xlsx"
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

        sheet.merge_range(0, 0, 1, 18, "Lead Vs Actual Report", format0)
        sheet.merge_range(2, 0, 2, 8,
                          "From Date: %s" % datetime.strptime(str(data['form']['from_date']), '%Y-%m-%d').strftime(
                              '%d-%b-%Y'), format1)
        # sheet.merge_range(2, 7, 2, 18, "Representative Name: %s" % data['representative_name'], format3)
        sheet.merge_range(2, 9, 2, 18, "Representative Name: %s" % data['representative_name'], format3)
        sheet.merge_range(3, 0, 3, 8,
                          "To Date: %s" % datetime.strptime(str(data['form']['to_date']), '%Y-%m-%d').strftime(
                              '%d-%b-%Y'), format1)
        sheet.merge_range(3, 9, 3, 18, None, format1)

        sheet.write(4, 0, 'Sl.', format2)
        sheet.write(4, 1, 'Customer Name', format2)
        sheet.write(4, 2, 'Address', format2)
        sheet.write(4, 3, 'Mobile No.', format2)
        sheet.write(4, 4, 'Expected Profit', format2)
        sheet.write(4, 5, 'Expected Products', format2)
        sheet.write(4, 6, 'Details', format2)
        sheet.write(4, 7, 'Location', format2)
        sheet.write(4, 8, 'Check In Time', format2)
        sheet.write(4, 9, 'Check Out Time', format2)
        sheet.write(4, 10, 'Representative Name', format2)
        sheet.write(4, 11, 'Attendance Location', format2)
        sheet.write(4, 12, 'Attendance Time', format2)
        sheet.write(4, 13, 'Remarks by GM, Sales', format2)
        sheet.write(4, 14, 'Status', format2)
        sheet.write(4, 15, 'Actual Sale', format2)
        sheet.write(4, 16, 'Actual Profit', format2)
        sheet.write(4, 17, 'Gap', format2)
        sheet.write(4, 18, 'Remarks by Sales Person', format2)

        row = 5
        col = 0
        sl_no = 1


        for line in data['csr']:
            address = []
            if line['street']:
                address.append(line['street'])
            if line['street2']:
                address.append(line['street'])
            if line['city']:
                address.append(line['city'])

            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['customer_name'], format5)
            col = col + 1
            sheet.write(row, col, ', '.join(address), format5)
            col = col + 1
            sheet.write(row, col, line['customer_mobile'], format5)
            col = col + 1
            sheet.write(row, col, '{0:,.2f}'.format(line['expected_profit']), format5)
            col = col + 1
            sheet.write(row, col, line['expected_products'], format5)
            col = col + 1
            sheet.write(row, col, line['details'], format5)
            col = col + 1
            sheet.write(row, col, line['location'], format5)
            col = col + 1

            check_in_str = str(line['check_in'])
            if len(check_in_str) > 19:
                check_in_str = check_in_str[0:19]
            check_out_str = str(line['check_out'])
            if len(check_out_str) > 19:
                check_out_str = check_out_str[0:19]

            # if line['check_in']:
            #     check_in = datetime.strptime(check_in_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     check_in = ''
            try:
                check_in = datetime.strptime(check_in_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            except:
                check_in = ''

            sheet.write(row, col, check_in, format5)
            col = col + 1
            # if line['check_out']:
            #     check_out = datetime.strptime(check_out_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     check_out = ''
            try:
                check_out = datetime.strptime(check_out_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            except:
                check_out = ''

            sheet.write(row, col, check_out, format5)
            col = col + 1
            sheet.write(row, col, line['representative_name'], format5)
            col = col + 1
            sheet.write(row, col, None, format5)
            col = col + 1
            # if line['att_check_in']:
            #     att_check_in = datetime.strptime(str(line['att_check_in']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            # else:
            #     att_check_in = None

            att_check_in_str = str(line['att_check_in'])
            if len(att_check_in_str) > 19:
                att_check_in_str = att_check_in_str[0:19]
            # att_check_out_str = str(line['att_check_out'])
            # if len(att_check_out_str) > 19:
            #     att_check_out_str = att_check_out_str[0:19]

            try:
                att_check_in = datetime.strptime(att_check_in_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
            except:
                att_check_in = ''


            sheet.write(row, col, att_check_in, format5)
            col = col + 1
            sheet.write(row, col, line['remarks'], format5)
            if line['actual_profit'] > line['expected_profit'] or line['actual_profit'] == line['expected_profit']:
                status = "Win"
            else:
                status = "Loss"
            col = col + 1
            sheet.write(row, col, status, format5)
            col = col + 1
            sheet.write(row, col, '{0:,.2f}'.format(line['actual_sales']), format5)
            col = col + 1
            sheet.write(row, col, '{0:,.2f}'.format(line['actual_profit']), format5)
            col = col + 1
            sheet.write(row, col, '{0:,.2f}'.format(line['gap']), format5)
            col = col + 1
            sheet.write(row, col, None, format5)

            row = row + 1
            col = 0
            sl_no = sl_no + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Lead vs Actual Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=lead.vs.actual.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def lead_vs_actual_report_sql(self, from_date, to_date, representative_id):
        representative_filter = ""
        representative_name = "All"

        if representative_id:
            representative_filter = "AND cl.representative_id = %s" % representative_id.id
            representative_name = representative_id.name

        data_sql = """
        
                    SELECT rp.name AS customer_name, mtbl.street, mtbl.street2, mtbl.city, mtbl.phone AS customer_mobile, COALESCE(mtbl.expected_profit, 0) AS expected_profit, 
                    array_to_string(array_agg(mtbl.product), ', ') AS expected_products, mtbl.details AS details,  mtbl.location AS location, 
                    mtbl.check_in_time + interval '0 hours' AS check_in, mtbl.check_out_time + interval '0 hours' AS check_out, he.name AS representative_name, ha.check_in + interval '0 hours' AS att_check_in, mtbl.remarks AS remarks, COALESCE(tbl2.actual_sales, 0) AS actual_sales,
                    COALESCE(tbl3.actual_profit, 0) AS actual_profit, COALESCE(mtbl.expected_profit - tbl3.actual_profit, 0) AS gap
                      FROM (
                        SELECT cl.id AS lead_id, pt.name AS product, cl.street, cl.street2, cl.city, cl.phone, cl.partner_id, cl.representative_id, cl.user_id, cl.expected_profit, cl.details, cl.location, cl.check_in_time, cl.check_out_time, cl.remarks
                        FROM crm_lead cl
                        LEFT JOIN crm_lead_product_product_rel clpr ON clpr.crm_lead_id = cl.id
                        LEFT JOIN product_product pp ON pp.id = clpr.product_product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        WHERE pt.state = 'approve' AND DATE(cl.check_in_time) BETWEEN '{0}' AND '{1}' {2}
                    ) mtbl
                    LEFT JOIN res_partner rp ON rp.id = mtbl.partner_id
                    LEFT JOIN hr_employee he ON he.id = mtbl.representative_id
                    LEFT JOIN hr_attendance ha ON (ha.employee_id = mtbl.representative_id AND ha.attendance_date = DATE(mtbl.check_in_time))
                    LEFT JOIN attendance_device ad ON ad.id = ha.checkin_device_id
                    LEFT JOIN (
                        SELECT so.opportunity_id AS crm_lead_id, so.id AS order_id, so.partner_id,
                        SUM(sol.price_total-(sol.cost_price+sol.other_cost_price)) AS actual_profit
                        FROM sale_order so
                        JOIN sale_order_line sol ON sol.order_id = so.id
                        WHERE DATE(so.date_order) BETWEEN '{0}' AND '{1}' AND so.state = 'done' AND so.invoice_status = 'invoiced'
                        GROUP BY so.partner_id, so.opportunity_id, so.id
                    ) tbl3 ON tbl3.crm_lead_id = mtbl.lead_id
                    LEFT JOIN (
                        SELECT amv.partner_id, amv.order_id,
                        SUM(CASE WHEN amv.type in ('out_invoice', 'out_refund') THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS actual_sales
                        FROM account_move amv
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}' AND amv.state = 'posted' AND amv.type in ('out_invoice', 'out_refund')
                        GROUP BY amv.partner_id, amv.order_id
                    ) tbl2 ON tbl2.order_id = tbl3.order_id
                    GROUP BY rp.name, mtbl.phone, mtbl.expected_profit, mtbl.details, mtbl.location, mtbl.check_in_time, mtbl.check_out_time, 
                    he.name, mtbl.remarks, ha.check_in,ad.location_id, mtbl.street, mtbl.street2, mtbl.city, tbl2.actual_sales,tbl3.actual_profit
                    """.format(from_date, to_date, representative_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        # dist = {
        #     'actual_sales' = float(actual_sales),
        # }

        data = {
            'model': "lead.vs.actual.report.wizard",
            'form': self.read()[0],
            'csr': data_res,
            'representative_name': representative_name,
        }
        return data
