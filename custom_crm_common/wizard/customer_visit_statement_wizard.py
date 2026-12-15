from odoo import fields, models, api, _, exceptions
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime, timedelta
from itertools import groupby
import pytz
from odoo.exceptions import UserError
try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class CustomerVisitStatementWizard(models.TransientModel):
    _name = "customer.visit.statement.wizard"
    _description = "customer.visit.statement.wizard"

    file_data = fields.Binary('Customer Visit Statement')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date', default=fields.Date.context_today)
    representative_id = fields.Many2one('hr.employee', string='Representative')

    @api.constrains('from_date', 'to_date')
    def date_constrains(self):
        if self.to_date < self.from_date:
            raise ValidationError(_('From date cannot be less than the to date.'))

    def customer_visit_statement_pdf(self):
        technician_obj = self.env['ir.model'].sudo().search([('model', '=', 'technician.location')], limit=1)
        if technician_obj:
            from_date = self.from_date
            to_date = self.to_date
            representative_id = self.representative_id

            # get data from sql
            data = self.customer_visit_statement_sql(from_date, to_date, representative_id)

            return self.env.ref(
                'custom_crm_common.customer_visit_statement_report_id').with_context(landscape=True).report_action(self,
                                                                                                                  data=data)
        else:
            raise UserError(
                _("Warning! Module not found.")
            )

    def customer_visit_statement_excel(self):
        technician_obj = self.env['ir.model'].sudo().search([('model', '=', 'technician.location')], limit=1)
        print(technician_obj)
        if not technician_obj:
            raise UserError(
                _("Warning! Module not found.")
            )
        if technician_obj:
            from_date = self.from_date
            to_date = self.to_date
            representative_id = self.representative_id

            # get data from sql
            data = self.customer_visit_statement_sql(from_date, to_date, representative_id)

            file_name = "Customer Visit Statement.xlsx"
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

            sheet = workbook.add_worksheet('Customer Visit Statement')

            sheet.merge_range(0, 0, 1, 15, "Customer Visit Statement", format0)
            sheet.merge_range(2, 0, 2, 8, "From Date: %s" % datetime.strptime(str(data['form']['from_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format1)
            sheet.merge_range(2, 9, 2, 15, "Representative Name: %s" % data['representative_name'], format3)
            sheet.merge_range(3, 0, 3, 8, "To Date: %s" % datetime.strptime(str(data['form']['to_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format1)
            sheet.merge_range(3, 9, 3, 15, None, format1)

            sheet.merge_range(4, 0, 5, 0, 'Sl.', format2)
            sheet.merge_range(4, 1, 5, 1, 'Customer Name', format1)
            sheet.merge_range(4, 2, 5, 2, 'Address', format1)
            sheet.merge_range(4, 3, 5, 3, 'Mobile No.', format2)
            sheet.merge_range(4, 4, 5, 4, 'Expected Profit', format1)
            sheet.merge_range(4, 5, 5, 5, 'Expected Products', format2)
            sheet.merge_range(4, 6, 5, 6, 'Details', format2)
            sheet.merge_range(4, 7, 5, 7, 'Location', format2)
            sheet.merge_range(4, 8, 5, 8, 'Check In Time', format2)
            sheet.merge_range(4, 9, 5, 9, 'Check Out Time', format2)
            sheet.merge_range(4, 10, 5, 10, 'Representative Name', format2)
            sheet.merge_range(4, 11, 4, 14, 'Attendance', format2)
            sheet.merge_range(4, 15, 5, 15, 'Remarks by GM, Sales', format2)

            sheet.write(5, 11, 'Check-in', format2)
            sheet.write(5, 12, 'Check-in Location', format2)
            sheet.write(5, 13, 'Check-out', format2)
            sheet.write(5, 14, 'Check-out Location', format2)

            row = 6
            col = 0
            sl_no = 1

            for line in data['csr']:
                # address = []
                # if line['street']:
                #     address.append(line['street'])
                # if line['street2']:
                #     address.append(line['street2'])
                # if line['city']:
                #     address.append(line['city'])
                #
                # if len(address) > 0:
                #     address_str = ', '.join(address)
                # else:
                #     address_str = '-'
                sheet.write(row, col, sl_no, format5)
                col = col + 1
                sheet.write(row, col, line['customer_name'], format4)
                col = col + 1
                sheet.write(row, col, line['address_str'], format4)
                col = col + 1
                sheet.write(row, col, line['customer_mobile'], format5)
                col = col + 1
                sheet.write(row, col, line['expected_profit'], format5)
                col = col + 1
                sheet.write(row, col, line['expected_products'], format4)
                col = col + 1
                sheet.write(row, col, line['details'], format5)
                col = col + 1
                sheet.write(row, col, line['location'], format5)
                col = col + 1
                # if line['check_in']:
                #     check_in = datetime.strptime(str(line['check_in']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                # else:
                #     check_in = None

                check_in_str = str(line['check_in'])
                if len(check_in_str) > 19:
                    check_in_str = check_in_str[0:19]
                check_out_str = str(line['check_out'])
                if len(check_out_str) > 19:
                    check_out_str = check_out_str[0:19]

                try:
                    check_in = datetime.strptime(check_in_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                except:
                    check_in = ''

                sheet.write(row, col, check_in, format5)
                col = col + 1
                # if line['check_out']:
                #     check_out = datetime.strptime(str(line['check_out']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                # else:
                #     check_out = None

                try:
                    check_out = datetime.strptime(check_out_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                except:
                    check_out = ''

                sheet.write(row, col, check_out, format5)
                col = col + 1

                representative_name = line['representative_name'] or line['representative_name2']

                sheet.write(row, col, representative_name, format5)
                col = col + 1

                # if line['att_check_in']:
                #     att_check_in = datetime.strptime(str(line['att_check_in']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                # else:
                #     att_check_in = None

                att_check_in_str = str(line['att_check_in'])
                if len(att_check_in_str) > 19:
                    att_check_in_str = att_check_in_str[0:19]
                att_check_out_str = str(line['att_check_out'])
                if len(att_check_out_str) > 19:
                    att_check_out_str = att_check_out_str[0:19]

                try:
                    att_check_in = datetime.strptime(att_check_in_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                except:
                    att_check_in = ''

                sheet.write(row, col, att_check_in, format5)
                col = col + 1
                sheet.write(row, col, line['check_in_location'], format5)
                col = col + 1

                # if line['att_check_out']:
                #     att_check_out = datetime.strptime(str(line['att_check_out']), '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                # else:
                #     att_check_out = None

                try:
                    att_check_out = datetime.strptime(att_check_out_str, '%Y-%m-%d %H:%M:%S').strftime('%d-%b-%Y %H:%M:%S')
                except:
                    att_check_out = ''

                sheet.write(row, col, att_check_out, format5)
                col = col + 1
                sheet.write(row, col, line['check_out_location'], format5)
                col = col + 1
                sheet.write(row, col, line['remarks'], format5)

                row = row + 1
                col = 0
                sl_no = sl_no + 1

            workbook.close()
            file_pointer.seek(0)
            file_data = base64.encodestring(file_pointer.read())
            self.write({'file_data': file_data})
            file_pointer.close()

            return {
                'name': 'Customer Visit Statement',
                'type': 'ir.actions.act_url',
                'url': '/web/binary/download_document?model=customer.visit.statement.wizard&field=file_data&id=%s&filename=%s' % (
                    self.id, file_name),
                'target': 'self',
            }

    def customer_visit_statement_sql(self, from_date, to_date, representative_id):
        print(representative_id)
        representative_filter = ""
        representative_filter2 = ""
        representative_name = "All"

        if representative_id:
            representative_filter = "AND cl.representative_id = %s" % representative_id.id
            representative_filter2 = "AND emp.id = %s" % representative_id.id
            representative_name = representative_id.name

        data_sql = """
                   SELECT tbl1.cust_name as customer_name,CONCAT(tbl1.street,' ',tbl1.street2,' ',tbl1.city) as address_str,tbl1.phone as customer_mobile,tbl1.exp_p as expected_profit,tbl1.product as expected_products,tbl1.details as details,tbl1.visit_address as location,tbl1.check_in as check_in,tbl1.check_out as check_out,tbl2.emp_name as representative_name,tbl1.representative_name as representative_name2,tbl2.att_dt as date,tbl2.in_time as att_check_in,tbl2.in_address as check_in_location,tbl2.out_address as check_out_location,tbl2.out_time as att_check_out,tbl1.remarks as remarks
                    FROM
                    (
                    SELECT CONCAT(cl.representative_id,'-', REPLACE(CAST(DATE(cl.check_in_time + interval '6 hours') AS VARCHAR),'-','')) as emp_dtno,rp.name as cust_name, pt.name AS product, cl.street, cl.street2, cl.city, cl.phone as phone, cl.partner_id, cl.expected_profit as exp_p, cl.details, cl.visit_address, cl.check_in_time + interval '6 hours' AS check_in, cl.check_out_time + interval '6 hours' AS check_out,he.name AS representative_name, cl.remarks
                            FROM crm_lead cl
                            LEFT JOIN crm_lead_product_product_rel clpr ON clpr.crm_lead_id = cl.id
                            LEFT JOIN product_product pp ON pp.id = clpr.product_product_id
                            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            LEFT JOIN res_partner rp ON rp.id = cl.partner_id		
                            LEFT JOIN hr_employee he ON he.id = cl.representative_id
                            WHERE pt.state = 'approve' AND DATE(cl.check_in_time) BETWEEN '{0}' AND '{1}' {2}
                    ) tbl1
                    FULL JOIN 
                    (select CONCAT(tl.technician_id,'-',REPLACE(CAST(tl.date AS VARCHAR),'-','')) as emp_dtno,emp.name as emp_name,tl.date as att_dt,tl.in_time,tl.in_address,tl.date,tl.out_time,tl.out_address 
                     from technician_location tl
                     JOIN hr_employee emp on tl.technician_id=emp.id
                     where tl.date BETWEEN '{0}' AND '{1}' {3}) tbl2
                    ON tbl1.emp_dtno=tbl2.emp_dtno
                    """.format(from_date, to_date, representative_filter, representative_filter2)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data = {
            'model': "customer.visit.statement.wizard",
            'form': self.read()[0],
            'csr': data_res,
            'representative_name': representative_name
        }
        return data
