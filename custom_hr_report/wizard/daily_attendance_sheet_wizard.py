from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime, timedelta
import copy
from itertools import groupby

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


def get_years():
    year_list = []
    crn_year = datetime.now().year
    for i in range(2021, crn_year + 5):
        year_list.append((str(i), str(i)))
    return year_list


class DailyAttendanceSheetWizard(models.TransientModel):
    _name = "daily.attendance.sheet.wizard"
    _description = "Daily Attendance Sheet Wizard"

    file_data = fields.Binary('Daily Attendance Sheet Wizard')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location',
                                       default=lambda self: self._get_work_loc(),
                                       domain=lambda self: self._set_domain_work_loc())
    department_ids = fields.Many2many('hr.department', string='Department')
    employee_id = fields.Many2one('hr.employee', string='Employee')
    status = fields.Selection(
        [('present', 'Present'),
         ('ab', 'Absent'),
         ('late_in', 'Late In'),
         ('early_out', 'Early Out'),
         ('leave', 'Leave'),
         ], string='Status')

    @api.model
    def _set_domain_work_loc(self):
        if self.env.user.work_location_id:
            return [('is_work_loc', '=', True), ('state', '=', 'done'),
                    ('id', '=', self.env.user.work_location_id.id)]
        else:
            return [('is_work_loc', '=', True), ('state', '=', 'done')]

    @api.model
    def _get_work_loc(self):
        if self.env.user.work_location_id:
            return self.env.user.work_location_id.id

    @api.onchange('work_location_id', 'department_ids')
    def _onchange_employees(self):
        domain = []

        if self.work_location_id:
            domain += [('work_location_id', '=', self.work_location_id.id)]

        if self.department_ids:
            domain += [('department_id', 'in', self.department_ids.ids)]

        return {'domain': {
            'employee_id': domain,
        }}

    # @api.constrains('from_date', 'to_date')
    # def date_constrains(self):
    #     from_date_year = datetime.strptime(str(self.from_date), '%Y-%m-%d').strftime('%Y')
    #     to_date_year = datetime.strptime(str(self.to_date), '%Y-%m-%d').strftime('%Y')
    #     if self.to_date < self.from_date:
    #         raise ValidationError(_('From date cannot be less than the to date.'))
    #
    #     if from_date_year != to_date_year:
    #         raise ValidationError(_('Validity from date and to date must be of the year.'))

    @api.constrains('from_date', 'to_date')
    def date_constrains(self):
        for rec in self:
            if rec.to_date < rec.from_date:
                raise ValidationError(_('From date cannot be greater than the end date.'))

    def daily_attendance_sheet_excel(self):
        from_date = self.from_date
        to_date = self.to_date
        work_location_id = self.work_location_id
        department_ids = self.department_ids
        employee_id = self.employee_id
        status = self.status

        # get data from sql
        data = self.daily_attendance_sheet_sql(from_date, to_date, work_location_id, department_ids, employee_id, status)

        from_date = datetime.strptime(str(from_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        to_date = datetime.strptime(str(to_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Daily Attendance Sheet (%s - %s).xlsx" % (data['form']['from_date'], data['form']['to_date'])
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

        sheet = workbook.add_worksheet('Daily Attendance Sheet')

        emp_id = -1
        total_emp = 0
        total_present = 0
        total_absent = 0
        total_late_in = 0
        total_early_out = 0
        total_leave = 0
        total_ph = 0
        total_wk = 0

        if employee_id:
            sheet.merge_range(0, 0, 0, 7, "{0}".format(data['form']['company_id'][1]), format0)
            sheet.merge_range(1, 0, 2, 7, "Daily Attendance Sheet", format0)

            sheet.merge_range(3, 0, 3, 3, 'From Date: {0}'.format(from_date), format1)
            sheet.merge_range(4, 0, 4, 3, 'To Date: {0}'.format(to_date), format1)
            sheet.merge_range(5, 0, 5, 3, 'Employee ID: {0}'.format(employee_id.id_card_no), format1)
            sheet.merge_range(6, 0, 6, 3, 'Employee: {0}'.format(employee_id.name), format1)

            sheet.merge_range(3, 4, 3, 7, 'Work Location: {0}'.format(employee_id.work_location_id.name), format1)
            sheet.merge_range(4, 4, 4, 7, 'Department: {0}'.format(employee_id.department_id.name), format1)
            sheet.merge_range(5, 4, 5, 7, 'Designation: {0}'.format(employee_id.job_id.name), format1)
            sheet.merge_range(6, 4, 6, 7, 'Joining Date: {0}'.format(data['emp_joining_date']), format1)

            sheet.write(7, 0, 'Date', format2)
            sheet.write(7, 1, 'Check-in', format2)
            sheet.write(7, 2, 'Check-out', format2)
            sheet.write(7, 3, 'Overtime', format2)
            sheet.write(7, 4, 'Late-in', format2)
            sheet.write(7, 5, 'Early Out', format2)
            sheet.write(7, 6, 'Auto/Manual', format2)
            sheet.write(7, 7, 'Status', format2)

            row = 8
            col = 0

            for rec in data['csr']:
                if emp_id != rec['emp_id']:
                    total_emp = total_emp + 1
                if (not data['form']['status'] or data['form']['status'] == 'present') and not rec['main_status']:
                    total_present = total_present + 1
                if (not data['form']['status'] or data['form']['status'] == 'ab') and rec['main_status'] == 'ab':
                    total_absent = total_absent + 1
                if (not data['form']['status'] or data['form']['status'] == 'late_in') and rec['late_in'] > 0:
                    total_late_in = total_late_in + 1
                if (not data['form']['status'] or data['form']['status'] == 'early_out') and rec['diff_time'] > 0:
                    total_early_out = total_early_out + 1
                if (not data['form']['status'] or data['form']['status'] == 'leave') and rec['main_status'] == 'leave':
                    total_leave = total_leave + 1
                if rec['main_status'] == 'ph':
                    total_ph = total_ph + 1
                if rec['main_status'] == 'weekend':
                    total_wk = total_wk + 1

                sheet.write(row, col, datetime.strptime(str(rec['date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                sheet.write(row, col + 1,
                            str(timedelta(hours=int(rec['check_in']), minutes=(rec['check_in'] * 60) % 60, seconds=00)),
                            format5)
                if rec['punch_count'] != 1:
                    sheet.write(row, col + 2,
                                str(timedelta(hours=int(rec['check_out']), minutes=(rec['check_out'] * 60) % 60,
                                              seconds=00)), format5)
                else:
                    sheet.write(row, col + 2, None, format5)
                sheet.write(row, col + 3,
                            str(timedelta(hours=int(rec['overtime']), minutes=(rec['overtime'] * 60) % 60,
                                          seconds=00)), format5)
                sheet.write(row, col + 4,
                            str(timedelta(hours=int(rec['late_in']), minutes=(rec['late_in'] * 60) % 60, seconds=00)),
                            format5)
                sheet.write(row, col + 5,
                            str(timedelta(hours=int(rec['diff_time']), minutes=(rec['diff_time'] * 60) % 60,
                                          seconds=00)), format5)
                # sheet.write(row, col + 1,
                #             datetime.strptime(str(rec['check_in'] + timedelta(hours=6)), '%Y-%m-%d %H:%M:%S').strftime(
                #                 '%d-%b-%Y %H:%M:%S'), format5)
                # sheet.write(row, col + 2,
                #             datetime.strptime(str(rec['check_out'] + timedelta(hours=6)), '%Y-%m-%d %H:%M:%S').strftime(
                #                 '%d-%b-%Y %H:%M:%S'), format5)
                # sheet.write(row, col + 3,
                #             str(timedelta(hours=int(rec['overtime']), minutes=(rec['overtime'] * 60) % 60,
                #                           seconds=00)), format5)
                # sheet.write(row, col + 4, str(timedelta(hours=int(rec['late_in']), minutes=(rec['late_in'] * 60) % 60,
                #                                         seconds=00)), format5)
                # sheet.write(row, col + 5,
                #             str(timedelta(hours=int(rec['diff_time']), minutes=(rec['diff_time'] * 60) % 60,
                #                           seconds=00)), format5)
                sheet.write(row, col + 6, rec['att_type'], format5)
                sheet.write(row, col + 7, rec['status'], format5)

                row = row + 1
                emp_id = rec['emp_id']

            final_row = row + 2
            final_col = 0
            sheet.write(final_row, final_col, 'Total Employee:', format8)
            sheet.write(final_row, final_col + 1, total_emp, format9)
            final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'present':
                sheet.write(final_row, final_col, 'Total Present:', format8)
                sheet.write(final_row, final_col + 1, total_present, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'ab':
                sheet.write(final_row, final_col, 'Total Absent:', format8)
                sheet.write(final_row, final_col + 1, total_absent, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'late_in':
                sheet.write(final_row, final_col, 'Total Late In:', format8)
                sheet.write(final_row, final_col + 1, total_late_in, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'early_out':
                sheet.write(final_row, final_col, 'Total Early Out:', format8)
                sheet.write(final_row, final_col + 1, total_early_out, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'leave':
                sheet.write(final_row, final_col, 'Total Leave:', format8)
                sheet.write(final_row, final_col + 1, total_leave, format9)
                final_row = final_row + 1
            sheet.write(final_row, final_col, 'Total Weekend:', format8)
            sheet.write(final_row, final_col + 1, total_wk, format9)
            final_row = final_row + 1
            sheet.write(final_row, final_col, 'Total Public Holiday:', format8)
            sheet.write(final_row, final_col + 1, total_ph, format9)

        else:
            sheet.merge_range(0, 0, 0, 12, "{0}".format(data['form']['company_id'][1]), format0)
            sheet.merge_range(1, 0, 2, 12, "Daily Attendance Sheet", format0)

            sheet.merge_range(3, 0, 3, 5, 'From Date: {0}'.format(from_date), format1)
            sheet.merge_range(4, 0, 4, 5, 'To Date: {0}'.format(to_date), format1)
            sheet.merge_range(5, 0, 5, 5, 'Work/Job Location: {0}'.format(data['work_location_name']), format1)

            sheet.merge_range(3, 6, 3, 12, 'Employee: {0}'.format(data['emp_name']), format1)
            sheet.merge_range(4, 6, 4, 12, 'Department: {0}'.format(data['dept_name']), format1)
            sheet.merge_range(5, 6, 5, 12, 'Status: {0}'.format(data['status_name']), format1)

            sheet.write(6, 0, 'Date', format2)
            sheet.write(6, 1, 'Employee', format2)
            sheet.write(6, 2, 'Employee ID', format2)
            sheet.write(6, 3, 'Work Location', format2)
            sheet.write(6, 4, 'Department', format2)
            sheet.write(6, 5, 'Designation', format2)
            sheet.write(6, 6, 'Check-in', format2)
            sheet.write(6, 7, 'Check-out', format2)
            sheet.write(6, 8, 'Overtime', format2)
            sheet.write(6, 9, 'Late-in', format2)
            sheet.write(6, 10, 'Early Out', format2)
            sheet.write(6, 11, 'Auto/Manual', format2)
            sheet.write(6, 12, 'Status', format2)

            row = 7
            col = 0

            for rec in data['csr']:
                if emp_id != rec['emp_id']:
                    total_emp = total_emp + 1
                if (not data['form']['status'] or data['form']['status'] == 'present') and not rec['main_status']:
                    total_present = total_present + 1
                if (not data['form']['status'] or data['form']['status'] == 'ab') and rec['main_status'] == 'ab':
                    total_absent = total_absent + 1
                if (not data['form']['status'] or data['form']['status'] == 'late_in') and rec['late_in'] > 0:
                    total_late_in = total_late_in + 1
                if (not data['form']['status'] or data['form']['status'] == 'early_out') and rec['diff_time'] > 0:
                    total_early_out = total_early_out + 1
                if (not data['form']['status'] or data['form']['status'] == 'leave') and rec['main_status'] == 'leave':
                    total_leave = total_leave + 1
                if rec['main_status'] == 'ph':
                    total_ph = total_ph + 1
                if rec['main_status'] == 'weekend':
                    total_wk = total_wk + 1

                sheet.write(row, col, datetime.strptime(str(rec['date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
                sheet.write(row, col + 1, rec['emp_name'], format5)
                sheet.write(row, col + 2, rec['id_card_no'], format5)
                sheet.write(row, col + 3, rec['loc_name'], format5)
                sheet.write(row, col + 4, rec['dept_name'], format5)
                sheet.write(row, col + 5, rec['desig_name'], format5)
                sheet.write(row, col + 6, str(timedelta(hours=int(rec['check_in']), minutes=(rec['check_in'] * 60) % 60,
                                                        seconds=00)), format5)
                if rec['punch_count'] != 1:
                    sheet.write(row, col + 7,
                                str(timedelta(hours=int(rec['check_out']), minutes=(rec['check_out'] * 60) % 60,
                                              seconds=00)), format5)
                else:
                    sheet.write(row, col + 7, None, format5)
                sheet.write(row, col + 8,
                            str(timedelta(hours=int(rec['overtime']), minutes=(rec['overtime'] * 60) % 60,
                                          seconds=00)), format5)
                sheet.write(row, col + 9, str(timedelta(hours=int(rec['late_in']), minutes=(rec['late_in'] * 60) % 60,
                                                        seconds=00)), format5)
                sheet.write(row, col + 10,
                            str(timedelta(hours=int(rec['diff_time']), minutes=(rec['diff_time'] * 60) % 60,
                                          seconds=00)), format5)
                sheet.write(row, col + 11, rec['att_type'], format5)
                sheet.write(row, col + 12, rec['status'], format5)

                row = row + 1
                emp_id = rec['emp_id']

            final_row = row + 2
            final_col = 0
            sheet.write(final_row, final_col, 'Total Employee:', format8)
            sheet.write(final_row, final_col + 1, total_emp, format9)
            final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'present':
                sheet.write(final_row, final_col, 'Total Present:', format8)
                sheet.write(final_row, final_col + 1, total_present, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'ab':
                sheet.write(final_row, final_col, 'Total Absent:', format8)
                sheet.write(final_row, final_col + 1, total_absent, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'late_in':
                sheet.write(final_row, final_col, 'Total Late In:', format8)
                sheet.write(final_row, final_col + 1, total_late_in, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'early_out':
                sheet.write(final_row, final_col, 'Total Early Out:', format8)
                sheet.write(final_row, final_col + 1, total_early_out, format9)
                final_row = final_row + 1
            if not data['form']['status'] or data['form']['status'] == 'leave':
                sheet.write(final_row, final_col, 'Total Leave:', format8)
                sheet.write(final_row, final_col + 1, total_leave, format9)
                final_row = final_row + 1
            sheet.write(final_row, final_col, 'Total Weekend:', format8)
            sheet.write(final_row, final_col + 1, total_wk, format9)
            final_row = final_row + 1
            sheet.write(final_row, final_col, 'Total Public Holiday:', format8)
            sheet.write(final_row, final_col + 1, total_ph, format9)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Daily Attendance Sheet',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=daily.attendance.sheet.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def daily_attendance_sheet_pdf(self):
        from_date = self.from_date
        to_date = self.to_date
        work_location_id = self.work_location_id
        department_ids = self.department_ids
        employee_id = self.employee_id
        status = self.status

        # get data from sql
        data = self.daily_attendance_sheet_sql(from_date, to_date, work_location_id, department_ids, employee_id, status)

        if employee_id:
            return self.env.ref(
                'custom_hr_report.daily_attendance_sheet_report_id').with_context(landscape=False).report_action(self,
                                                                                                                 data=data)
        else:
            return self.env.ref(
                'custom_hr_report.daily_attendance_sheet_report_id').with_context(landscape=True).report_action(self,
                                                                                                                data=data)

    def daily_attendance_sheet_sql(self, from_date, to_date, work_location_id, department_ids, employee_id, status):
        work_loc_filter = ""
        work_loc_filter2 = ""
        dept_filter = ""
        dept_filter2 = ""
        emp_filter = ""
        emp_filter2 = ""
        work_location_name = "All"
        dept_name = "All"
        status_filter = ""
        status_name = "All"

        if work_location_id:
            work_loc_filter = "AND hre.work_location_id = %s" % work_location_id.id
            work_loc_filter2 = "AND hl.work_location_id = %s" % work_location_id.id
            work_location_name = work_location_id.name

        if len(department_ids) > 1:
            dept_filter = "AND hre.department_id in {0}".format(tuple(department_ids.ids))
            dept_filter2 = "AND hl.department_id in {0}".format(tuple(department_ids.ids))
            dept_name = ", ".join([d.name for d in department_ids])
        elif len(department_ids) == 1:
            dept_filter = "AND hre.department_id = %s" % department_ids.id
            dept_filter2 = "AND hl.department_id = %s" % department_ids.id
            dept_name = department_ids.name

        if employee_id:
            emp_filter = "AND hre.id = %s" % employee_id.id
            emp_filter2 = "AND hl.employee_id = %s" % employee_id.id

        if status == 'present':
            status_filter = "WHERE main_tbl.status IS NULL"
            status_name = 'Present'
        elif status == 'ab':
            status_filter = "WHERE main_tbl.status = 'ab'"
            status_name = 'Absent'
        elif status == 'late_in':
            status_filter = "WHERE main_tbl.late_in > 0"
            status_name = 'Late In'
        elif status == 'early_out':
            status_filter = "WHERE main_tbl.diff_time > 0 AND main_tbl.status IS NULL"
            status_name = 'Early Out'
        elif status == 'leave':
            status_filter = "WHERE main_tbl.status = 'leave'"
            status_name = 'Leave'

        # data_sql = """
        #             SELECT tbl1.tr_date, hre.id AS emp_id, hre.name AS emp_name, hre.id_card_no, tbl1.check_in, tbl1.check_out, tbl1.overtime,
        #             tbl1.att_type, sl.name AS loc_name, hd.name AS dept_name, hj.name AS desig_name, tbl1.late_in, tbl1.diff_time
        #             FROM (
        #                 SELECT tr_date::DATE, hra.employee_id, hra.check_in, hra.check_out, hra.overtime,
        #                 CASE WHEN manual_flag=1 THEN COALESCE('Manual', '') ELSE 'Auto' END AS att_type, hra.late_in, hra.diff_time
        #                 FROM generate_series(
        #                   '{0}'::DATE,
        #                   '{1}'::DATE,
        #                   '1 day'::INTERVAL
        #                 ) tr_date
        #                 LEFT JOIN hr_attendance hra ON hra.attendance_date = tr_date
        #                 WHERE DATE(attendance_date) BETWEEN '{0}' AND '{1}'
        #                 GROUP BY tr_date, hra.employee_id, hra.check_in, hra.check_out, hra.overtime, hra.manual_flag, hra.late_in, hra.diff_time
        #                 ORDER BY tr_date, hra.employee_id
        #             ) tbl1
        #             LEFT JOIN hr_employee hre ON hre.id = tbl1.employee_id
        #             LEFT JOIN hr_contract hc ON hc.id = hre.contract_id
        #             LEFT JOIN hr_department hd ON hd.id = hre.department_id
        #             LEFT JOIN hr_job hj ON hj.id = hre.job_id
        #             LEFT JOIN stock_location sl ON sl.id = hre.work_location_id
        #             WHERE hc.state = 'open' {2} {3} {4}
        #             ORDER BY tbl1.tr_date, hre.name
        #             """.format(from_date, to_date, work_loc_filter, dept_filter, emp_filter)

        data_sql = """
                    SELECT main_tbl.date, main_tbl.emp_id, main_tbl.emp_name, main_tbl.joining_date, COALESCE(main_tbl.id_card_no, '') AS id_card_no, COALESCE(main_tbl.loc_name, '') AS loc_name, COALESCE(main_tbl.dept_name, '') AS dept_name, COALESCE(main_tbl.desig_name, '') AS desig_name, COALESCE(main_tbl.ac_sign_in, 0) AS check_in, COALESCE(main_tbl.ac_sign_out, 0) AS check_out, COALESCE(main_tbl.punch_count, 0) AS punch_count,COALESCE(main_tbl.overtime, 0) AS overtime,
                         main_tbl.att_type, COALESCE(main_tbl.late_in, 0) AS late_in, COALESCE(main_tbl.diff_time, 0) AS diff_time, main_tbl.status AS main_status,
                         CASE WHEN main_tbl.status IS NULL THEN 'Present' ELSE 
                         CASE WHEN main_tbl.status='ab' THEN 'Absent' ELSE 
                         CASE WHEN main_tbl.status='weekend' THEN 'Weekend' ELSE
                         CASE WHEN main_tbl.status='ph' THEN 'Public Holiday' ELSE
                         CASE WHEN main_tbl.status='leave' THEN leave_tbl.leave_name ELSE ''
                         END END END END END AS status
                    FROM(
                        SELECT tbl1.date, hre.id AS emp_id, hre.name AS emp_name, hre.id_card_no,hre.initial_employment_date AS joining_date, tbl1.ac_sign_in, tbl1.ac_sign_out, tbl1.punch_count, tbl1.overtime, tbl1.att_type, 
                        sl.name AS loc_name, hd.name AS dept_name, hj.name AS desig_name, tbl1.late_in, tbl1.diff_time, tbl1.status
                        FROM (
                            SELECT eatsl.date, eatsl.employee_id, eatsl.ac_sign_in, eatsl.ac_sign_out, eatsl.overtime, eatsl.punch_count,
                            CASE WHEN eatsl.manual_flag=1 THEN COALESCE('Manual', '') ELSE 'Auto' END AS att_type, eatsl.late_in, eatsl.diff_time, eatsl.status
                            FROM employee_attendance_sheet_line eatsl
                            WHERE DATE(date) BETWEEN '{0}' AND '{1}'
                            GROUP BY eatsl.date, eatsl.employee_id, eatsl.ac_sign_in, eatsl.ac_sign_out, eatsl.status, eatsl.overtime, eatsl.punch_count, eatsl.late_in, eatsl.diff_time, eatsl.manual_flag
                            ORDER BY eatsl.date, eatsl.employee_id
                        ) tbl1
                        LEFT JOIN hr_employee hre ON hre.id = tbl1.employee_id
                        LEFT JOIN hr_contract hc ON hc.id = hre.contract_id
                        LEFT JOIN hr_department hd ON hd.id = hre.department_id
                        LEFT JOIN hr_job hj ON hj.id = hre.job_id
                        LEFT JOIN stock_location sl ON sl.id = hre.work_location_id
                        WHERE hc.state = 'open' {2} {3} {4}
                        ORDER BY tbl1.date, hre.name
                    ) main_tbl
                    LEFT JOIN (
                        SELECT hld.leave_date, hl.employee_id, hlt.name AS leave_name
                        FROM hr_leave hl
                        JOIN hr_leave_details hld ON hld.leave_id = hl.id
                        JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
                        WHERE hl.state='validate' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}' {5} {6} {7}
                        ORDER BY hld.leave_date, hl.employee_id
                    ) leave_tbl ON leave_tbl.leave_date = main_tbl.date AND leave_tbl.employee_id = main_tbl.emp_id
                    {8}
                    ORDER BY main_tbl.date, main_tbl.emp_name
                    """.format(from_date, to_date, work_loc_filter, dept_filter, emp_filter, work_loc_filter2,
                               dept_filter2, emp_filter2, status_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        emp_id_card_no = ""
        emp_name = "All"
        emp_work_loc_name = ""
        emp_dept_name = "All"
        emp_des_name = ""
        emp_joining_date = ""

        if employee_id:
            emp_id_card_no = employee_id.id_card_no
            emp_name = employee_id.name
            emp_work_loc_name = employee_id.work_location_id.name
            emp_dept_name = employee_id.department_id.name
            emp_des_name = employee_id.job_id.name
            emp_joining_date = employee_id.initial_employment_date

        data = {
            'model': "daily.attendance.sheet.wizard",
            'form': self.read()[0],
            'csr': data_res,
            'work_location_name': work_location_name,
            'dept_name': dept_name,
            'status_name': status_name,
            'emp_id_card_no': emp_id_card_no,
            'emp_name': emp_name,
            'emp_work_loc_name': emp_work_loc_name,
            'emp_dept_name': emp_dept_name,
            'emp_des_name': emp_des_name,
            'emp_joining_date': emp_joining_date,

        }
        return data
