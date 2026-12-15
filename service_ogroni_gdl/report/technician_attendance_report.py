from datetime import datetime, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class TechnicianAttendanceReport(models.Model):
    _name = "technician.attendance.report"
    _description = "Customer Registered Through Apps Report"

    from_date = fields.Date(string='From Date', required=True)
    to_date = fields.Date(string='To Date', required=True)
    technician_id = fields.Many2one('hr.employee', string='Technician')

    @api.constrains('from_date', 'to_date')
    def check_end_date(self):
        if self.from_date:
            if self.from_date > self.to_date:
                raise ValidationError(_("Registration From Date shouldn't be greater than Registration To Date"))

    def technician_attendance_report_pdf(self):
        data = {
            'from_date': self._context.get('from_date', None),
            'to_date': self._context.get('to_date', None),
            'technician': self._context.get('technician_id', None),
        }

        customer = self.query_result(data)

        filter = {
            'from_date': self.date_format(data['from_date']),
            'to_date': self.date_format(data['to_date']),
        }

        data = {
            'model': 'res.partner',
            'form': self.read()[0],
            'csr': customer,
            'record': filter,
        }

        return self.env.ref('service_ogroni_gdl.technician_attendance_report_tmpl').report_action(self, data=data)

    def date_format(self, date):
        response = ''
        if date:
            response = datetime.strptime(date, '%Y-%m-%d').strftime('%d-%b-%Y')
        return response

    def query_result(self, data):
        query_str, technician = '', []

        sdt = data['from_date']
        edt = data['to_date']
        tech_id = data['technician']
        str = ''
        if sdt and edt:
            str += "'{0}' AND '{1}'".format(sdt, edt)

        if self.technician_id:
            str += " AND tl.technician_id = {0}".format(tech_id)

        query = """SELECT tl.date,
                          hre.name,
                          tl.in_time,
                          tl.in_address,
                          tl.out_time,
                          tl.out_address
                    FROM hr_employee hre
                    LEFT JOIN technician_location tl
                        ON (hre.id = tl.technician_id)
                    WHERE tl.date BETWEEN %s""" % str
        self._cr.execute(query)
        count = 1
        for rec in self._cr.fetchall():
            in_time = datetime.strptime(rec[2], '%Y-%m-%d %H:%M:%S') + timedelta(hours=6) if rec[2] else ''
            out_time = datetime.strptime(rec[4], '%Y-%m-%d %H:%M:%S') + timedelta(hours=6) if rec[4] else ''

            list = {
                'sl': count,
                'date': rec[0],
                'name': rec[1],
                'check_in_time': in_time.strftime('%Y-%m-%d %H:%M:%S') if in_time else '',
                'check_in_location': rec[3],
                'check_out_time': out_time.strftime('%Y-%m-%d %H:%M:%S') if out_time else '',
                'check_out_location': rec[5],
            }
            count += 1
            technician.append(list)

        return technician

    def technician_attendance_report_excel(self):

        data = {
            'from_date': self._context.get('from_date', None),
            'to_date': self._context.get('to_date', None),
            'technician': self._context.get('technician_id', None),
        }
        data['line'] = self.query_result(data)
        return self.env.ref('service_ogroni_gdl.technician_attendance_report_xlsx').with_context().report_action(
            self, data=data)


class TechnicianAttendanceReportXLSX(models.AbstractModel):
    _name = 'report.service_ogroni_gdl.technician_attendance_report_xlsx'
    _description = 'Technician Attendance Excel Report'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        header_left = workbook.add_format({'align': 'centre', 'valign': 'vcenter', 'bold': True, 'size': 12})
        header_centre = workbook.add_format({'align': 'centre', 'valign': 'vcenter', 'bold': True, 'size': 14})
        bold = workbook.add_format({'align': 'left', 'bold': True})

        worksheet = workbook.add_worksheet('Technician Attendance Report')
        worksheet.set_column('A:A', 10)
        worksheet.set_column('B:B', 10)
        worksheet.set_column('C:C', 20)
        worksheet.set_column('D:D', 20)
        worksheet.set_column('E:E', 20)
        worksheet.set_column('F:F', 20)
        worksheet.set_column('G:G', 20)
        worksheet.merge_range('A1:G1', 'Technician Attendance Report', header_centre)

        worksheet.write('B3', 'From Date:', bold)
        worksheet.write('C3', data['from_date'])
        worksheet.write('B4', 'To Date:', bold)
        worksheet.write('C4', data['to_date'])

        row, col = 6, 0

        worksheet.write(row, col, 'SL', header_left)
        worksheet.write(row, col + 1, 'Date', header_left)
        worksheet.write(row, col + 2, 'Technician Name', header_left)
        worksheet.write(row, col + 3, 'Check In Time', header_left)
        worksheet.write(row, col + 4, 'Check In Location', header_left)
        worksheet.write(row, col + 5, 'Check Out Time', header_left)
        worksheet.write(row, col + 6, 'Check Out Location', header_left)

        row += 1
        for rec in data['line']:
            worksheet.write(row, col, rec['sl'])
            worksheet.write(row, col + 1, rec['date'])
            worksheet.write(row, col + 2, rec['name'])
            worksheet.write(row, col + 3, rec['check_in_time'])
            worksheet.write(row, col + 4, rec['check_in_location'])
            worksheet.write(row, col + 5, rec['check_out_time'])
            worksheet.write(row, col + 6, rec['check_out_location'])
            row += 1
