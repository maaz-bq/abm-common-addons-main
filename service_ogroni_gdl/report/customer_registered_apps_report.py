from datetime import datetime, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CustomerRegisteredAppsReport(models.Model):
    _name = "customer.registered.apps.report"
    _description = "Customer Registered Through Apps Report"

    reg_start_date = fields.Date(string='From Date', required=True)
    reg_end_date = fields.Date(string='To Date', required=True)
    login_start_date = fields.Date(string='From Date')
    login_end_date = fields.Date(string='To Date')

    @api.constrains('reg_start_date', 'reg_end_date', 'login_start_date', 'login_end_date')
    def check_end_date(self):
        if self.reg_start_date:
            if self.reg_start_date > self.reg_end_date:
                raise ValidationError(_("Registration From Date shouldn't be greater than Registration To Date"))

    def customer_registered_apps_report_pdf(self):
        data = {
            'reg_start_date': self._context.get('reg_start_date', None),
            'reg_end_date': self._context.get('reg_end_date', None),
        }

        customer = self.query_result(data)

        filter = {
            'reg_start_date': self.date_format(data['reg_start_date']),
            'reg_end_date': self.date_format(data['reg_end_date']),
        }

        data = {
            'model': 'res.partner',
            'form': self.read()[0],
            'csr': customer,
            'record': filter,
        }

        return self.env.ref('service_ogroni_gdl.customer_registered_apps_report_tmpl').report_action(self, data=data)

    def date_format(self, date):
        response = ''
        if date:
            response = datetime.strptime(date, '%Y-%m-%d').strftime('%d-%b-%Y')
        return response

    def query_result(self, data):
        query_str, customer = '', []

        sdt = data['reg_start_date'] + " 00:00:00"
        edt = data['reg_end_date'] + " 23:59:59"
        start_date = datetime.strptime(sdt, '%Y-%m-%d %H:%M:%S') - timedelta(hours=6)
        end_date = datetime.strptime(edt, '%Y-%m-%d %H:%M:%S') - timedelta(hours=6)

        records = self.env['res.partner'].search(
            [('registration_time', '>=', start_date), ('registration_time', '<=', end_date)])

        count = 1
        for rec in records:
            reg_time, log_time = '', ''
            if rec.registration_time:
                reg_time = rec.registration_time + timedelta(hours=6)
                reg_time = reg_time.strftime('%Y-%m-%d %H:%M:%S')

            if rec.last_login_time:
                log_time = rec.last_login_time + timedelta(hours=6)
                log_time = log_time.strftime('%Y-%m-%d %H:%M:%S')

            list = {
                'sl': count,
                'name': rec.name,
                'mobile': rec.mobile or '',
                'registration_time': reg_time,
                'login_time': log_time,
            }
            count = count + 1
            customer.append(list)

        return customer

    def customer_registered_apps_report_excel(self):

        data = {
            'reg_start_date': self._context.get('reg_start_date', None),
            'reg_end_date': self._context.get('reg_end_date', None),
        }
        data['line'] = self.query_result(data)
        return self.env.ref('service_ogroni_gdl.customer_registered_apps_report_xlsx').with_context().report_action(
            self, data=data)


class CustomerRegisteredAppsXLSX(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.customer_registered_apps_xlsx'
    _description = 'report.service_ogroni_gdl.customer_registered_apps_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        header_left = workbook.add_format({'align': 'centre', 'valign': 'vcenter', 'bold': True, 'size': 12})
        header_centre = workbook.add_format({'align': 'centre', 'valign': 'vcenter', 'bold': True, 'size': 14})
        bold = workbook.add_format({'align': 'left', 'bold': True})

        worksheet = workbook.add_worksheet('Customer Registered Through Apps')
        worksheet.set_column('A:A', 10)
        worksheet.set_column('B:B', 40)
        worksheet.set_column('C:C', 20)
        worksheet.set_column('D:D', 20)
        worksheet.set_column('E:E', 20)
        worksheet.merge_range('A1:E1', 'Customer Registered Through Apps', header_centre)

        worksheet.merge_range('B2:C2', 'Registration:', bold)
        worksheet.write('B3', 'From Date:', bold)
        worksheet.write('C3', data['reg_start_date'])
        worksheet.write('B4', 'To Date:', bold)
        worksheet.write('C4', data['reg_end_date'])

        row, col = 6, 0

        worksheet.write(row, col, 'SL', header_left)
        worksheet.write(row, col + 1, 'Customer Name', header_left)
        worksheet.write(row, col + 2, 'CUSTOMER Mobile', header_left)
        worksheet.write(row, col + 3, 'Registration Time', header_left)
        worksheet.write(row, col + 4, 'Last Login Time', header_left)

        row += 1
        for rec in data['line']:
            worksheet.write(row, col, rec['sl'])
            worksheet.write(row, col + 1, rec['name'])
            worksheet.write(row, col + 2, rec['mobile'])
            worksheet.write(row, col + 3, rec['registration_time'])
            worksheet.write(row, col + 4, rec['login_time'])
            row += 1
