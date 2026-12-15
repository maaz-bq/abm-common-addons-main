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


def get_years():
    year_list = []
    crn_year = datetime.now().year
    for i in range(2022, crn_year + 5):
        year_list.append((str(i), str(i)))
    return year_list


class AppAttendanceReportWizard(models.TransientModel):
    _name = "app.attendance.report.wizard"
    _description = "App Attendance Report Wizard"

    file_data = fields.Binary('Attendance Summary Report Wizard')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    department_id = fields.Many2one('hr.department', string='Department')
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location',
                                       default=lambda self: self._get_work_loc(),
                                       domain=lambda self: self._set_domain_work_loc())
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    employee_id = fields.Many2one('hr.employee', string='Employee')

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    @api.model
    def _set_domain_work_loc(self):
        if self.env.user.work_location_id:
            return [('is_work_loc', '=', True), ('state', '=', 'done'), ('id', '=', self.env.user.work_location_id.id)]
        else:
            return [('is_work_loc', '=', True), ('state', '=', 'done')]

    @api.model
    def _get_work_loc(self):
        if self.env.user.work_location_id:
            return self.env.user.work_location_id.id

    @api.onchange('work_location_id', 'department_id')
    def _onchange_employees(self):
        domain = []

        if self.work_location_id:
            domain += [('work_location_id', '=', self.work_location_id.id)]

        if self.department_id:
            domain += [('department_id', '=', self.department_id.id)]

        return {'domain': {
            'employee_id': domain,
        }}

    def app_attendance_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        department_id = self.department_id
        work_location_id = self.work_location_id
        employee_id = self.employee_id

        # get data from sql
        data = self.app_attendance_report_sql(start_date, end_date, department_id, work_location_id, employee_id)

        start_date = start_date.strftime('%d-%b-%Y')
        end_date = end_date.strftime('%d-%b-%Y')

        file_name = "App Attendance Report.xlsx"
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

        sheet = workbook.add_worksheet('App Attendance Report')

        sheet.merge_range(0, 0, 0, 6, "{0}".format(data['form']['company_id'][1]), format0)
        sheet.merge_range(1, 0, 2, 6,
                          "App Attendance Report (%s To %s)" % (start_date, end_date), format0)

        sheet.write(3, 0, 'SL', format2)
        sheet.write(3, 1, 'Date', format2)
        sheet.write(3, 2, 'Employee Name', format1)
        sheet.write(3, 3, 'Department', format1)
        sheet.write(3, 4, 'Designation', format1)
        sheet.write(3, 5, 'Work Location', format1)
        sheet.write(3, 6, 'Start Work Time', format2)
        sheet.write(3, 7, 'Start Work Location', format2)
        sheet.write(3, 8, 'End Work Time', format2)
        sheet.write(3, 9, 'End Work Location', format2)

        row = 4
        col = 0
        sl = 1
        for rec in data['csr']:
            sheet.write(row, col, sl, format5)
            col += 1
            sheet.write(row, col, rec['date'], format5)
            col += 1
            sheet.write(row, col, rec['emp_name'], format4)
            col += 1
            sheet.write(row, col, rec['dept_name'], format4)
            col += 1
            sheet.write(row, col, rec['des_name'], format4)
            col += 1
            sheet.write(row, col, rec['loc_name'], format4)
            col += 1
            sheet.write(row, col, rec['in_time'], format5)
            col += 1
            sheet.write(row, col, rec['in_address'], format5)
            col += 1
            sheet.write(row, col, rec['out_time'], format5)
            col += 1
            sheet.write(row, col, rec['out_address'], format5)

            col = 0
            row = row + 1
            sl += 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'App Attendance Summary Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=app.attendance.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def app_attendance_report_sql(self, start_date, end_date, department_id, work_location_id, employee_id):
        dept_name = "All"
        work_location_name = "All"
        emp_name = "All"
        domain = [('date', '>=', start_date), ('date', '<=', end_date)]

        if department_id:
            domain += [('technician_id.department_id', '=', department_id.id)]
            dept_name = department_id.display_name

        if work_location_id:
            domain += [('technician_id.work_location_id', '=', work_location_id.id)]
            work_location_name = work_location_id.display_name
        if employee_id:
            domain += [('technician_id', '=', employee_id.id)]
            emp_name = employee_id.name

        att_rows = self.env['technician.location'].sudo().search(domain)

        data_list = []

        for rec in att_rows:
            vals = {
                'date': datetime.strptime(str(rec.date), '%Y-%m-%d').strftime('%d-%b-%Y') if rec.date else '',
                'emp_name': rec.technician_id.name,
                'dept_name': rec.technician_id.department_id.name or '',
                'des_name': rec.technician_id.job_id.name or '',
                'loc_name': rec.technician_id.work_location_id.display_name or '',
                'in_time': str(rec.in_time)[0:19] if rec.in_time else '',
                'out_time': str(rec.out_time)[0:19] if rec.out_time else '',
                'in_address': rec.in_address or '',
                'out_address': rec.out_address or '',
            }
            data_list.append(vals)

        data = {
            'model': "app.attendance.report.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'work_loc_name': work_location_name,
            'dept_name': dept_name,
            'emp_name': emp_name,
        }
        return data
