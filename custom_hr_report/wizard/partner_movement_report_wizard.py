import base64
import requests

import pytz
from odoo import fields, models
from datetime import datetime, timedelta
from io import BytesIO

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter


class DailyAttendanceSheetWizard(models.TransientModel):
    _name = "partner.movement.report.wizard"
    _description = "Movement Report Wizard"

    file_data = fields.Binary('Movement Report Wizard')
    date = fields.Date(string='Date')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    employee_ids = fields.Many2many('hr.employee', string='Employee')
    department_ids = fields.Many2many('hr.department', string='Department')

    def get_xlsx_report(self):
        # get data from sql
        data = self.partner_movement_record_data(self.date, self.employee_ids,self.department_ids)

        date = datetime.strptime(str(self.date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Partner Movement Report (%s).xlsx" % (data['form']['date'])
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        # main header formatting
        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        # column header formatting
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('center')
        format2.set_border()

        # body formatting
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('center')
        format5.set_border()

        # grand total formatting
        format9 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format9.set_border()

        sheet = workbook.add_worksheet('Partner Movement Sheet')

        sheet.merge_range(0, 0, 1, 8, "{0}".format(data['form']['company_id'][1]), format0)
        sheet.merge_range(2, 0, 3, 8, "Partner Movement Sheet", format0)

        sheet.merge_range(5, 0, 5, 3, 'Time', format2)
        sheet.merge_range(5, 4, 5, 6, 'Area', format2)
        sheet.merge_range(5, 7, 5, 8, 'Notes', format2)

        row = 6
        col = 0
        if data['csr']:
            current_employee_id = data['csr'][0]['employee_id']
            sheet.merge_range(4, 0, 4, 5, '{0}'.format(current_employee_id[1]), format9)
            sheet.merge_range(4, 6, 4, 8, 'Date: {0}'.format(self.date), format9)

            for rec in data['csr']:
                if current_employee_id != rec['employee_id']:
                    current_employee_id = rec['employee_id']

                    row += 1

                    sheet.merge_range(row, 0, row, 5, '{0} #{1}'.format(rec['employee_id'][1], rec['employee_id'][0]), format9)
                    sheet.merge_range(row, 6, row, 8, 'Date: {0}'.format(self.date), format9)
                    row += 1

                    sheet.merge_range(row, 0, row, 3, 'Time', format2)
                    sheet.merge_range(row, 4, row, 6, 'Area', format2)
                    sheet.merge_range(row, 7, row, 8, 'Notes', format2)
                    row += 1

                sheet.merge_range(row, col, row, col+3, str(rec['record_time'].strftime('%H:%M')), format5)
                sheet.merge_range(row, col+4, row, col+6, str(rec['area']), format5)
                if rec['notes']:
                    sheet.merge_range(row, col+7, row, col+8, str(rec['notes']), format5)
                else:
                    sheet.merge_range(row, col+7, row, col+8, str(''), format5)
                row = row + 1

        final_row = row + 2
        final_col = 0

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodebytes(file_pointer.read())
        # get base url 
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        attachment_obj = self.env['ir.attachment']
        # create attachment 
        attachment_id = attachment_obj.create(
            {'name': file_name.split('.')[0], 'store_fname': file_name, 'datas': file_data })
        # prepare download url 
        download_url = '/web/content/' + str(attachment_id.id) + '?download=true'
        # download 
        return {
            "type": "ir.actions.act_url",
            "url": str(base_url) + str(download_url),
            "target": "new",
        }

    def partner_movement_record_pdf(self):
        data = self.partner_movement_record_data(self.date, self.employee_ids,self.department_ids)
        data['date'] = self.date
        return self.env.ref(
            'custom_hr_report.partner_movement_report_id').with_context(landscape=False).report_action(self, data=data)

    def get_location_data(self, lat, lon):
        url = "https://nominatim.openstreetmap.org/reverse.php"
        params = {
            "lat": lat,
            "lon": lon,
            "zoom": 18,
            "format": "jsonv2"
        }
        headers = {
            "User-Agent": "GreenDotLimited/1.0 (ict02@greendotbd.com)",
            "Accept-Language": "en"
        }
        response = requests.get(url, params=params, headers=headers)
        if response.status_code == 200:
            return {"data": response.json()}
        else:
            return {"error": f"Failed to fetch data. Status code: {response.status_code}"}

    def partner_movement_record_data(self, date, employee_ids,department_ids):

        employees = [employee_id.id for employee_id in employee_ids]
        search_domain=[
            ('record_time', '>=', datetime.strftime(date, "%Y-%m-%d %H:%M:%S")),
            ('record_time', '<=', datetime.strftime(date + timedelta(days=1), "%Y-%m-%d 23:59:59"))
        ]
        if employees:
            search_domain.append(('employee_id', 'in', employees))
        if department_ids:
            search_domain.append(('department_id', '=', department_ids.id))

        data_res = self.env['partner.movement'].search_read(search_domain, order="employee_id asc,record_time desc")
        local_tz = pytz.timezone(self.env.user.partner_id.tz or 'GMT')
        for rec in data_res:
            location = self.get_location_data(rec['latitude'], rec['longitude'])

            if location.get('data'):
                rec['area'] = location['data']['display_name']

            rec['record_time'] = rec['record_time'].astimezone(local_tz)
        data = {
            'model': "partner.movement.report.wizard",
            'form': self.read()[0],
            'csr': data_res
        }

        return data
