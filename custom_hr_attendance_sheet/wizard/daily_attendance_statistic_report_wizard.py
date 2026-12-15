from odoo import fields, models, api, _, exceptions
from odoo.exceptions import ValidationError
from calendar import monthrange
import datetime
from datetime import datetime, date, timedelta
import copy
import pytz


try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class DailyAttendanceStatisticReportWizard(models.TransientModel):
    _name = "daily.attendance.statistic.report.wizard"
    _description = "Daily Attendance Statistic Report Wizard"

    def get_years(self):
        """ Get company start year and display_year from res_company """
        year_list = []
        company = self.env.company
        if company.start_date:
            # start_year = int(str(company.start_date).split("-")[0])
            start_year = company.start_date.year
            if company.display_year:
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
        else:
            if company.display_year:
                start_year = datetime.today().year
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
            else:
                list_format = '%s' % datetime.today().year, datetime.today().year
                year_list.append(list_format)
        return year_list

    file_data = fields.Binary('Daily Attendance Statistic Report Wizard')
    year = fields.Selection(get_years, string='Year', default=str(datetime.today().year))
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    department_ids = fields.Many2many('hr.department', string='Department')
    employee_id = fields.Many2one('hr.employee', string='Employee')
    month = fields.Selection([
        ('01', 'January'),
        ('02', 'February'),
        ('03', 'March'),
        ('04', 'April'),
        ('05', 'May'),
        ('06', 'June'),
        ('07', 'July'),
        ('08', 'August'),
        ('09', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December'),
    ], string='Month')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    is_deducted = fields.Boolean(string='Apply Late/Early Policy', default=False)
    report_type = fields.Selection([
        ('all', 'All'),
        ('current_emp', 'Current Employee'),
        ('resign_emp', 'Resign Employee'),
    ], string='Report Type', default='all')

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

    work_location_id = fields.Many2one('stock.location', string='Work/Job Location', default=lambda self: self._get_work_loc(), domain=lambda self: self._set_domain_work_loc())

    @api.onchange('year', 'month')
    def _onchange_date_range(self):
        if self.month:
            m = int(self.month)
        else:
            m = datetime.today().month
        if self.year:
            y = int(self.year)
        else:
            y = datetime.today().year
        ndays = monthrange(y, m)[1]
        self.start_date = date(y, m, 1)
        self.end_date = date(y, m, ndays)

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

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

    def daily_attendance_statistic_report_html(self):
        year = self.year
        month = self.month
        work_location_id = self.work_location_id
        department_ids = self.department_ids
        employee_id = self.employee_id
        report_type = self.report_type

        # get data from sql
        if self._context.get('is_sheet'):
            data = self.daily_attendance_statistic_report_sql_sheet(year, month, work_location_id, department_ids, employee_id, report_type)
        else:
            data = self.daily_attendance_statistic_report_sql_att(year, month, work_location_id, department_ids, employee_id, report_type)

        return self.env.ref(
            'custom_hr_attendance_sheet.daily_attendance_statistic_report_view_tmpl').with_context(landscape=True).report_action(self, data=data)

    def daily_attendance_statistic_report_pdf(self):
        year = self.year
        month = self.month
        work_location_id = self.work_location_id
        department_ids = self.department_ids
        employee_id = self.employee_id
        report_type = self.report_type

        # get data from sql
        # if self._context.get('is_sheet'):
        #     data = self.daily_attendance_statistic_report_sql_sheet(year, month, work_location_id, department_id, employee_id, report_type)
        # else:
        data = self.daily_attendance_statistic_report_sql_att(year, month, work_location_id, department_ids, employee_id, report_type)

        return self.env.ref(
            'custom_hr_attendance_sheet.daily_attendance_statistic_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def daily_attendance_statistic_report_excel(self):
        year = self.year
        month = self.month
        work_location_id = self.work_location_id
        department_ids = self.department_ids
        employee_id = self.employee_id
        report_type = self.report_type

        # get data from sql
        if self._context.get('is_sheet'):
            data = self.daily_attendance_statistic_report_sql_sheet(year, month, work_location_id, department_ids, employee_id, report_type)
        else:
            data = self.daily_attendance_statistic_report_sql_att(year, month, work_location_id, department_ids, employee_id, report_type)

        file_name = "Daily Attendance Statistic Report ({0} - {1}).xlsx".format(data['month'], data['year'])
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

        sheet = workbook.add_worksheet('Daily Attendance Statistic Report')

        day_list = data['day_list']
        week_days = data['week_days']

        # heading start
        main_head_col = 11 + len(day_list)
        sheet.merge_range(0, 0, 0, main_head_col, "{0}".format(data['form']['company_id'][1]), format0)
        sheet.merge_range(1, 0, 2, main_head_col, "Daily Attendance Statistic Report ({0} - {1})".format(data['month'], data['year']), format0)

        sheet.merge_range(3, 0, 3, int(main_head_col/2), 'Work/Job Location: {0}'.format(data['work_location_name']), format1)
        sheet.merge_range(3, int(main_head_col/2) + 1, 3, main_head_col, 'Department Name: {0}'.format(data['dept_name']), format3)
        # heading end

        sheet.merge_range(4, 0, 5, 0, 'Sl. No.', format2)
        sheet.merge_range(4, 1, 5, 1, 'Employee ID', format1)
        sheet.merge_range(4, 2, 5, 2, 'Employee Name', format2)
        sheet.merge_range(4, 3, 5, 3, 'Device ID', format2)
        sheet.merge_range(4, 4, 5, 4, 'Work/Job Location', format1)

        head_col = 5

        for i in range(len(day_list)):
            sheet.write(4, head_col, day_list[i], format2)

            head_col = head_col + 1

        sheet.merge_range(4, head_col, 5, head_col, 'Working Days', format2)
        sheet.merge_range(4, head_col + 1, 5, head_col + 1, 'Present Days', format2)
        sheet.merge_range(4, head_col + 2, 5, head_col + 2, 'Absent Days', format2)
        sheet.merge_range(4, head_col + 3, 5, head_col + 3, 'Late Days', format2)
        sheet.merge_range(4, head_col + 4, 5, head_col + 4, 'Early Days', format2)
        sheet.merge_range(4, head_col + 5, 5, head_col + 5, 'Unpaid Leave', format2)
        sheet.merge_range(4, head_col + 6, 5, head_col + 6, 'Leave Days', format2)

        head_col2 = 5

        for j in range(len(week_days)):
            sheet.write(5, head_col2, week_days[j], format2)

            head_col2 = head_col2 + 1

        # excel body
        row = 6
        col = 0
        att_col = 5

        sl_no = 1

        for line in data['csr']:
            if not (line['work_days'] == 0 and line['present_days'] == 0 and line['absent_days'] == 0 and line['late_days'] == 0 and line['early_out'] == 0 and line['leave_days'] == 0):
                sheet.write(row, col, sl_no, format5)
                sheet.write(row, col + 1, line['old_emp_id'], format4)
                sheet.write(row, col + 2, line['emp_name'], format5)
                sheet.write(row, col + 3, line['device_id'], format5)
                sheet.write(row, col + 4, line['loc_name'], format4)

                att_dict = line['att_day_list'][0]

                for line2 in att_dict:
                    sheet.write(row, att_col, att_dict[str(line2)], format5)

                    att_col = att_col + 1

                sheet.write(row, att_col, line['work_days'], format5)
                sheet.write(row, att_col + 1, line['present_days'], format5)
                sheet.write(row, att_col + 2, line['absent_days'], format5)
                sheet.write(row, att_col + 3, line['late_days'], format5)
                sheet.write(row, att_col + 4, line['early_out'], format5)
                sheet.write(row, att_col + 5, line['unpaid_leave_days'], format5)
                sheet.write(row, att_col + 6, line['leave_days'], format5)

                row = row + 1
                sl_no = sl_no + 1
                att_col = 5

        if data['leave_type_names']:
            sheet.merge_range(row+1, 0, row+1, main_head_col, 'Present="P", Absent="A", Overtime="OT", Weekend="W", Public Holiday="PH", {0}, Late & Early Out="LE", Late="L", Early Out="E", One Time Punch="O", Late & One Time Punch="LO"'.format(data['leave_type_names']), format1)
        else:
            sheet.merge_range(row+1, 0, row+1, main_head_col, 'Present="P", Absent="A", Overtime="OT", Weekend="W", Public Holiday="PH", Late & Early Out="LE", Late="L", Early Out="E", One Time Punch="O", Late & One Time Punch="LO"', format1)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Daily Attendance Statistic Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=daily.attendance.statistic.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    # def _get_float_from_time(self, time):
    #     str_time = datetime.strftime(time, "%H:%M")
    #     split_time = [int(n) for n in str_time.split(":")]
    #     float_time = split_time[0] + split_time[1] / 60.0
    #     return float_time
    #
    # def get_attendance_intervals(self, employee, day_start, day_end, tz):
    #     """
    #     :param employee:
    #     :param day_start:datetime the start of the day in datetime format
    #     :param day_end: datetime the end of the day in datetime format
    #     :return:
    #     """
    #     day_start_native = day_start.replace(tzinfo=tz).astimezone(
    #         pytz.utc).replace(tzinfo=None)
    #     day_end_native = day_end.replace(tzinfo=tz).astimezone(
    #         pytz.utc).replace(tzinfo=None)
    #     res = []
    #     attendances = self.env['hr.attendance'].sudo().search(
    #         [('employee_id.id', '=', employee.id),
    #          ('check_in', '>=', day_start_native),
    #          ('check_in', '<=', day_end_native)],
    #         order="check_in")
    #     for att in attendances:
    #         check_in = att.check_in
    #         check_out = att.check_out
    #         if not check_out:
    #             continue
    #         res.append((check_in, check_out))
    #     return res
    #
    # def _get_emp_leave_intervals(self, emp, start_datetime=None, end_datetime=None):
    #     leaves = []
    #     leave_obj = self.env['hr.leave']
    #     leave_ids = leave_obj.search([
    #         ('employee_id', '=', emp.id),
    #         ('state', '=', 'validate')])
    #
    #     for leave in leave_ids:
    #         date_from = leave.date_from
    #         if end_datetime and date_from > end_datetime:
    #             continue
    #         date_to = leave.date_to
    #         if start_datetime and date_to < start_datetime:
    #             continue
    #         leaves.append((date_from, date_to))
    #     return leaves
    #
    # def get_public_holiday(self, date, emp):
    #     public_holiday = []
    #     public_holidays = self.env['hr.public.holiday'].sudo().search(
    #         [('date_from', '<=', date), ('date_to', '>=', date),
    #          ('state', '=', 'active')])
    #     for ph in public_holidays:
    #         if not ph.emp_ids:
    #             return public_holidays
    #         if emp.id in ph.emp_ids.ids:
    #             public_holiday.append(ph.id)
    #     return public_holiday
    #
    # def get_att(self, start_date, end_date, employee_id, policy_id):
    #     att_line = []
    #     from_date = start_date
    #     to_date = end_date
    #     emp = employee_id
    #     tz = pytz.timezone(emp.tz)
    #     if not tz:
    #         raise exceptions.Warning(
    #             "Please add time zone for employee : %s" % emp.name)
    #     calendar_id = emp.contract_id.resource_calendar_id
    #     if not calendar_id:
    #         raise ValidationError(_(
    #             'Please add working hours to the %s `s contract ' % emp.name))
    #     if not policy_id:
    #         raise ValidationError(_(
    #             'Please add Attendance Policy to the %s `s contract ' % emp.name))
    #
    #     all_dates = [(from_date + timedelta(days=x)) for x in
    #                  range((to_date - from_date).days + 1)]
    #     abs_cnt = 0
    #
    #     # check in start and end time from attendance policy
    #     check_in_start = timedelta(hours=int(policy_id.check_in_start), minutes=(policy_id.check_in_start*60) % 60, seconds=00)
    #     check_in_end = timedelta(hours=int(policy_id.check_in_end), minutes=(policy_id.check_in_end*60) % 60, seconds=00)
    #
    #     for day in all_dates:
    #         day_start = datetime(day.year, day.month, day.day)
    #         day_end = day_start.replace(hour=23, minute=59,
    #                                     second=59)
    #         day_str = str(day.weekday())
    #         date = day.strftime('%Y-%m-%d')
    #         work_intervals = calendar_id.att_get_work_intervals(day_start,
    #                                                             day_end, tz)
    #         attendance_intervals = self.get_attendance_intervals(emp,
    #                                                              day_start,
    #                                                              day_end,
    #                                                              tz)
    #         leaves = self._get_emp_leave_intervals(emp, day_start, day_end)
    #         public_holiday = self.get_public_holiday(date, emp)
    #         reserved_intervals = []
    #         overtime_policy = policy_id.get_overtime()
    #         abs_flag = False
    #         if work_intervals:
    #             if public_holiday:
    #                 if attendance_intervals:
    #                     for attendance_interval in attendance_intervals:
    #                         overtime = attendance_interval[1] - \
    #                                    attendance_interval[0]
    #                         float_overtime = overtime.total_seconds() / 3600
    #                         if float_overtime <= overtime_policy[
    #                             'ph_after']:
    #                             act_float_overtime = float_overtime = 0
    #                         else:
    #                             act_float_overtime = (float_overtime -
    #                                                   overtime_policy[
    #                                                       'ph_after'])
    #                             float_overtime = (float_overtime -
    #                                               overtime_policy[
    #                                                   'ph_after']) * \
    #                                              overtime_policy['ph_rate']
    #                         ac_sign_in = pytz.utc.localize(
    #                             attendance_interval[0]).astimezone(tz)
    #                         float_ac_sign_in = self._get_float_from_time(
    #                             ac_sign_in)
    #                         ac_sign_out = pytz.utc.localize(
    #                             attendance_interval[1]).astimezone(tz)
    #                         worked_hours = attendance_interval[1] - \
    #                                        attendance_interval[0]
    #                         float_worked_hours = worked_hours.total_seconds() / 3600
    #                         float_ac_sign_out = float_ac_sign_in + float_worked_hours
    #                         values = {
    #                             'date': date,
    #                             'day': day_str,
    #                             'pl_sign_in': 0,
    #                             'pl_sign_out': 0,
    #                             'ac_sign_in': float_ac_sign_in,
    #                             'ac_sign_out': float_ac_sign_out,
    #                             'worked_hours': float_worked_hours,
    #                             # 'o_worked_hours': float_worked_hours,
    #                             'overtime': float_overtime,
    #                             'act_overtime': act_float_overtime,
    #                             'late_in': 0,
    #                             'diff_time': 0,
    #                             'att_sheet_id': self.id,
    #                             'status': 'ph',
    #                             'note': _("working on Public Holiday")
    #                         }
    #                         att_line.append(values)
    #                 else:
    #                     values = {
    #                         'date': date,
    #                         'day': day_str,
    #                         'pl_sign_in': 0,
    #                         'pl_sign_out': 0,
    #                         'worked_hours': 0,
    #                         'late_in': 0,
    #                         'diff_time': 0,
    #                         'att_sheet_id': self.id,
    #                         'status': 'ph',
    #                     }
    #                     att_line.append(values)
    #             else:
    #                 for i, work_interval in enumerate(work_intervals):
    #                     float_worked_hours = 0
    #                     att_work_intervals = []
    #                     diff_intervals = []
    #                     late_in_interval = []
    #                     diff_time = timedelta(hours=00, minutes=00, seconds=00)
    #                     late_in = timedelta(hours=00, minutes=00, seconds=00)
    #                     overtime = timedelta(hours=00, minutes=00, seconds=00)
    #                     for j, att_interval in enumerate(attendance_intervals):
    #
    #                         # check in time
    #                         check_in_time = att_interval[0]
    #
    #                         # work interval including check in start time from attendance policy
    #                         work_in_with_check_in_start = (work_interval[0] - check_in_start)
    #
    #                         # work interval including check in end time from attendance policy
    #                         work_in_with_check_in_end = (work_interval[0] + check_in_end)
    #
    #                         if work_in_with_check_in_start < check_in_time < work_in_with_check_in_end:
    #                             current_att_interval = att_interval
    #                             if i + 1 < len(work_intervals):
    #                                 next_work_interval = work_intervals[i + 1]
    #                                 if max(next_work_interval[0], current_att_interval[0]) < min(next_work_interval[1],
    #                                                                                              current_att_interval[
    #                                                                                                  1]):
    #                                     split_att_interval = (next_work_interval[0], current_att_interval[1])
    #                                     current_att_interval = (current_att_interval[0], next_work_interval[0])
    #                                     attendance_intervals[j] = current_att_interval
    #                                     attendance_intervals.insert(j + 1, split_att_interval)
    #                             att_work_intervals.append(current_att_interval)
    #
    #                         # if (max(work_interval[0], att_interval[0]) < min(work_interval[1], att_interval[1])) and (check_in_time > work_in_with_check_in_start and check_in_time < work_in_with_check_in_end):
    #                         #     current_att_interval = att_interval
    #                         #     if i + 1 < len(work_intervals):
    #                         #         next_work_interval = work_intervals[i + 1]
    #                         #         if max(next_work_interval[0], current_att_interval[0]) < min(next_work_interval[1], current_att_interval[1]):
    #                         #             split_att_interval = (next_work_interval[0], current_att_interval[1])
    #                         #             current_att_interval = (current_att_interval[0],next_work_interval[0])
    #                         #             attendance_intervals[j] = current_att_interval
    #                         #             attendance_intervals.insert(j + 1,split_att_interval)
    #                         #     att_work_intervals.append(current_att_interval)
    #                         #
    #                         # # if check-in and check-in before work interval start then present + early out
    #                         # elif (att_interval[0] < work_interval[0] and att_interval[1] < work_interval[0]) and (check_in_time > work_in_with_check_in_start and check_in_time < work_in_with_check_in_end):
    #                         #     current_att_interval = att_interval
    #                         #     if i + 1 < len(work_intervals):
    #                         #         next_work_interval = work_intervals[i + 1]
    #                         #         if max(next_work_interval[0], current_att_interval[0]) < min(next_work_interval[1], current_att_interval[1]):
    #                         #             split_att_interval = (next_work_interval[0], current_att_interval[1])
    #                         #             current_att_interval = (current_att_interval[0],next_work_interval[0])
    #                         #             attendance_intervals[j] = current_att_interval
    #                         #             attendance_intervals.insert(j + 1,split_att_interval)
    #                         #     att_work_intervals.append(current_att_interval)
    #                     reserved_intervals += att_work_intervals
    #                     pl_sign_in = self._get_float_from_time(pytz.utc.localize(work_interval[0]).astimezone(tz))
    #                     pl_sign_out = self._get_float_from_time(pytz.utc.localize(work_interval[1]).astimezone(tz))
    #                     pl_sign_in_time = pytz.utc.localize(work_interval[0]).astimezone(tz)
    #                     pl_sign_out_time = pytz.utc.localize(work_interval[1]).astimezone(tz)
    #                     ac_sign_in = 0
    #                     ac_sign_out = 0
    #                     status = ""
    #                     note = ""
    #                     if att_work_intervals:
    #                         if len(att_work_intervals) > 1:
    #                             # print("there is more than one interval for that work interval")
    #                             late_in_interval = (work_interval[0], att_work_intervals[0][0])
    #                             overtime_interval = (work_interval[1], att_work_intervals[-1][1])
    #                             if overtime_interval[1] < overtime_interval[0]:
    #                                 overtime = timedelta(hours=0, minutes=0, seconds=0)
    #                             else:
    #                                 overtime = overtime_interval[1] - overtime_interval[0]
    #                             remain_interval = (att_work_intervals[0][1], work_interval[1])
    #                             # print'first remain intervals is',remain_interval
    #                             for att_work_interval in att_work_intervals:
    #                                 float_worked_hours += (att_work_interval[1] - att_work_interval[0]).total_seconds() / 3600
    #                                 # print'float worked hors is', float_worked_hours
    #                                 if att_work_interval[1] <= remain_interval[0]:
    #                                     continue
    #                                 if att_work_interval[0] >= remain_interval[1]:
    #                                     break
    #                                 if remain_interval[0] < att_work_interval[0] < remain_interval[1]:
    #                                     diff_intervals.append((remain_interval[0], att_work_interval[0]))
    #                                     remain_interval = (att_work_interval[1], remain_interval[1])
    #                             if remain_interval and remain_interval[0] <= work_interval[1]:
    #                                 diff_intervals.append((remain_interval[0],work_interval[1]))
    #                             ac_sign_in = self._get_float_from_time(
    #                                 pytz.utc.localize(att_work_intervals[0][0]).astimezone(tz))
    #                             ac_sign_out = self._get_float_from_time(
    #                                 pytz.utc.localize(att_work_intervals[-1][1]).astimezone(tz))
    #                             ac_sign_out = ac_sign_in + ((att_work_intervals[-1][1] - att_work_intervals[0][0]).total_seconds() / 3600)
    #                         else:
    #                             late_in_interval = (work_interval[0], att_work_intervals[0][0])
    #                             overtime_interval = (work_interval[1], att_work_intervals[-1][1])
    #                             if overtime_interval[1] < overtime_interval[0]:
    #                                 overtime = timedelta(hours=0, minutes=0, seconds=0)
    #                                 diff_intervals.append((overtime_interval[1], overtime_interval[0]))
    #                             else:
    #                                 overtime = overtime_interval[1] - overtime_interval[0]
    #                             ac_sign_in = self._get_float_from_time(pytz.utc.localize(att_work_intervals[0][0]).astimezone(tz))
    #                             ac_sign_out = self._get_float_from_time(pytz.utc.localize(att_work_intervals[0][1]).astimezone(tz))
    #                             worked_hours = att_work_intervals[0][1] - att_work_intervals[0][0]
    #                             float_worked_hours = worked_hours.total_seconds() / 3600
    #                             ac_sign_out = ac_sign_in + float_worked_hours
    #                     else:
    #                         late_in_interval = []
    #                         diff_intervals.append((work_interval[0], work_interval[1]))
    #                         if attendance_intervals:
    #                             ac_sign_in = self._get_float_from_time(
    #                                 pytz.utc.localize(attendance_intervals[0][0]).astimezone(tz))
    #                             ac_sign_out = self._get_float_from_time(
    #                                 pytz.utc.localize(attendance_intervals[-1][1]).astimezone(tz))
    #
    #                         status = "ab"
    #
    #                     if diff_intervals:
    #                         for diff_in in diff_intervals:
    #                             if leaves:
    #                                 status = "leave"
    #                                 diff_clean_intervals = calendar_id.att_interval_without_leaves(
    #                                     diff_in, leaves)
    #                                 for diff_clean in diff_clean_intervals:
    #                                     diff_time += diff_clean[1] - diff_clean[0]
    #                             else:
    #                                 diff_time += diff_in[1] - diff_in[0]
    #                     if late_in_interval:
    #                         if late_in_interval[1] < late_in_interval[0]:
    #                             late_in = timedelta(hours=0, minutes=0,
    #                                                 seconds=0)
    #                         else:
    #                             if leaves:
    #                                 late_clean_intervals = calendar_id.att_interval_without_leaves(
    #                                     late_in_interval, leaves)
    #                                 for late_clean in late_clean_intervals:
    #                                     late_in += late_clean[1] - late_clean[0]
    #                             else:
    #                                 late_in = late_in_interval[1] - late_in_interval[0]
    #                     float_overtime = overtime.total_seconds() / 3600
    #                     if float_overtime <= overtime_policy['wd_after']:
    #                         act_float_overtime = float_overtime = 0
    #                     else:
    #                         act_float_overtime = float_overtime
    #                         float_overtime = float_overtime * overtime_policy['wd_rate']
    #                     float_late = late_in.total_seconds() / 3600
    #                     act_float_late = late_in.total_seconds() / 3600
    #                     policy_late = policy_id.get_late(float_late)
    #                     float_diff = diff_time.total_seconds() / 3600
    #                     if status == 'ab':
    #                         if not abs_flag:
    #                             abs_cnt += 1
    #                         abs_flag = True
    #
    #                         act_float_diff = float_diff
    #                         float_diff = policy_id.get_absence(float_diff, abs_cnt)
    #                     else:
    #                         act_float_diff = float_diff
    #                         float_diff = policy_id.get_diff(float_diff)
    #                     values = {
    #                         'date': date,
    #                         'day': day_str,
    #                         'pl_sign_in': pl_sign_in,
    #                         'pl_sign_out': pl_sign_out,
    #                         'ac_sign_in': ac_sign_in,
    #                         'ac_sign_out': ac_sign_out,
    #                         'late_in': policy_late,
    #                         'act_late_in': act_float_late,
    #                         'worked_hours': 0,
    #                         'overtime': float_overtime,
    #                         'act_overtime': act_float_overtime,
    #                         'diff_time': float_diff,
    #                         'act_diff_time': act_float_diff,
    #                         'status': status,
    #                         'att_sheet_id': self.id
    #                     }
    #                     att_line.append(values)
    #         else:
    #             if attendance_intervals:
    #                 # print "thats weekend be over time "
    #                 for attendance_interval in attendance_intervals:
    #                     overtime = attendance_interval[1] - \
    #                                attendance_interval[0]
    #                     ac_sign_in = pytz.utc.localize(
    #                         attendance_interval[0]).astimezone(tz)
    #                     ac_sign_out = pytz.utc.localize(
    #                         attendance_interval[1]).astimezone(tz)
    #                     float_overtime = overtime.total_seconds() / 3600
    #                     if float_overtime <= overtime_policy['we_after']:
    #                         float_overtime = 0
    #                         act_float_overtime = 0
    #                     else:
    #                         act_float_overtime = float_overtime
    #                         float_overtime = act_float_overtime * \
    #                                          overtime_policy['we_rate']
    #                     ac_sign_in = pytz.utc.localize(
    #                         attendance_interval[0]).astimezone(tz)
    #                     ac_sign_out = pytz.utc.localize(
    #                         attendance_interval[1]).astimezone(tz)
    #                     worked_hours = attendance_interval[1] - \
    #                                    attendance_interval[0]
    #                     float_worked_hours = worked_hours.total_seconds() / 3600
    #                     values = {
    #                         'date': date,
    #                         'day': day_str,
    #                         'pl_sign_in': 0,
    #                         'pl_sign_out': 0,
    #                         'ac_sign_in': self._get_float_from_time(
    #                             ac_sign_in),
    #                         'ac_sign_out': self._get_float_from_time(
    #                             ac_sign_out),
    #                         'overtime': float_overtime,
    #                         'act_overtime': act_float_overtime,
    #                         'worked_hours': float_worked_hours,
    #                         'late_in': 0,
    #                         'diff_time': 0,
    #                         'att_sheet_id': self.id,
    #                         'status': 'weekend',
    #                         'note': _("working in weekend")
    #                     }
    #                     att_line.append(values)
    #             else:
    #                 values = {
    #                     'date': date,
    #                     'day': day_str,
    #                     'pl_sign_in': 0,
    #                     'pl_sign_out': 0,
    #                     'worked_hours': 0,
    #                     'late_in': 0,
    #                     'diff_time': 0,
    #                     'att_sheet_id': self.id,
    #                     'status': 'weekend',
    #                     'note': ""
    #                 }
    #                 att_line.append(values)
    #
    #     if policy_id.work_day_without_week_ph:
    #         no_of_day_list = [rec['date'] for rec in att_line if rec['status'] not in ("weekend", "ph")]
    #     else:
    #         no_of_day_list = [rec['date'] for rec in att_line]
    #
    #     no_of_days = len(set(no_of_day_list))
    #
    #     no_presence = len([rec['date'] for rec in att_line if (rec['pl_sign_in'] > 0 and rec['status']=='')])
    #     no_absence = len([rec['date'] for rec in att_line if (rec['diff_time'] > 0 and rec['status']=='ab')])
    #     try:
    #         if self.is_deducted:
    #             actual_diff_count = len([rec['date'] for rec in att_line if (rec['diff_time'] > 0 and rec['status']!='ab')]) / policy_id.salary_ded_count_early_out
    #         else:
    #             actual_diff_count = len([rec['date'] for rec in att_line if (rec['diff_time'] > 0 and rec['status']!='ab')])
    #     except:
    #         actual_diff_count = 0
    #
    #     try:
    #         if self.is_deducted:
    #             actual_late_count = len([rec['date'] for rec in att_line if rec['late_in'] > 0]) / policy_id.salary_ded_count_late
    #         else:
    #             actual_late_count = len([rec['date'] for rec in att_line if rec['late_in'] > 0])
    #     except:
    #         actual_late_count = 0
    #
    #     return {'att_line': att_line, 'no_of_days': no_of_days, 'no_presence': no_presence, 'no_absence': no_absence, 'actual_diff_count': int(actual_diff_count), 'actual_late_count': int(actual_late_count)}

    def daily_attendance_statistic_report_sql_att(self, year, month, work_location_id, department_ids, employee_id, report_type):
        # m = int(month)
        # y = int(year)
        # ndays = monthrange(y, m)[1]
        start_date = self.start_date
        end_date = self.end_date
        delta = (end_date - start_date).days + 1

        if delta > 31:
            raise ValidationError('Unable to process due to date range is more than 31 days.')

        date_list = [(start_date + timedelta(days=i)) for i in range(delta)]

        day_list = [i.day for i in date_list]

        week_days = []

        for rec in date_list:
            if rec.weekday() == 0:
                week_days.append('Mon')
            elif rec.weekday() == 1:
                week_days.append('Tue')
            elif rec.weekday() == 2:
                week_days.append('Wed')
            elif rec.weekday() == 3:
                week_days.append('Thu')
            elif rec.weekday() == 4:
                week_days.append('Fri')
            elif rec.weekday() == 5:
                week_days.append('Sat')
            else:
                week_days.append('Sun')

        att_day_list = [{str(rec).replace('-', ''): '' for rec in date_list}]

        work_loc_filter = ""
        work_loc_filter2 = ""
        dept_filter = ""
        dept_filter2 = ""
        emp_filter = ""
        emp_filter2 = ""
        deductFilter = "False"
        work_location_name = "All"
        dept_name = "All"
        report_type_filter = ""
        domain = []

        if work_location_id:
            domain += [('work_location_id', '=', work_location_id.id)]
            work_loc_filter = "AND hre.work_location_id = %s" % work_location_id.id
            work_loc_filter2 = "AND hl.work_location_id = %s" % work_location_id.id
            work_location_name = work_location_id.display_name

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

        if self.is_deducted:
            deductFilter = "True"

        if self.report_type == 'current_emp':
            report_type_filter = "AND hre.resigned = False"
        elif self.report_type == 'resign_emp':
            report_type_filter = "AND hre.resigned = True"

        # data_sql = """
        #             SELECT main_tbl.emp_id, main_tbl.emp_name, main_tbl.old_emp_id, main_tbl.loc_name, main_tbl.device_id,
        #             (SELECT COUNT(hld.id) AS leave_days
        #             FROM hr_leave hl
        #             JOIN hr_leave_details hld ON hld.leave_id = hl.id
        #             WHERE hl.state='validate' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}' AND hl.employee_id = main_tbl.emp_id)
        #             FROM(
        #                 SELECT emp_tbl.emp_id, emp_tbl.em_name AS emp_name, emp_tbl.old_emp_id AS old_emp_id, stl.name AS loc_name, emp_tbl.device_id
        #                 FROM (
        #                     SELECT hre.id AS emp_id, hre.work_location_id AS work_location_id, hre.id_card_no AS old_emp_id, hre.name AS em_name, hre.device_user_id AS device_id
        #                     FROM hr_employee hre
        #                     JOIN hr_contract hc ON hc.employee_id = hre.id
        #                     WHERE hc.state='open' {2} {3} {4}
        #                 ) emp_tbl
        #                 LEFT JOIN stock_location stl ON stl.id = emp_tbl.work_location_id
        #             ) main_tbl
        #             ORDER BY main_tbl.old_emp_id, main_tbl.emp_name
        #             """.format(start_date, end_date, work_loc_filter, dept_filter, emp_filter)
        # self.env.cr.execute(data_sql)
        # data_res = self.env.cr.dictfetchall()

        data_sql = """
                    SELECT COALESCE(main_tbl.work_loc_id, 100000) AS work_location_id, sl.name AS loc_name,
                    main_tbl.emp_id, main_tbl.old_emp_id, main_tbl.emp_name, main_tbl.device_id,
                    COALESCE(SUM(CASE WHEN hap.work_day_without_week_ph = True THEN main_tbl.no_of_days ELSE 
                    CASE WHEN hap.work_day_without_week_ph = False THEN main_tbl.no_of_days_w ELSE 0 END END)::INT, 0) AS no_of_days,
                    COALESCE((CASE WHEN main_tbl.is_deduct = False THEN SUM(main_tbl.present_day ) ELSE
                                CASE WHEN main_tbl.is_deduct = True THEN (SUM(CASE WHEN hap.work_day_without_week_ph = True THEN main_tbl.no_of_days ELSE 
                    CASE WHEN hap.work_day_without_week_ph = False THEN main_tbl.no_of_days_w ELSE 0 END END) - (COALESCE(SUM(main_tbl.act_late_days/NULLIF(hap.salary_ded_count_late, 0))::INT, 0) + main_tbl.absent_day)) ELSE 0 END END)::INT, 0) AS no_presence,
                    COALESCE((CASE WHEN main_tbl.is_deduct = False THEN SUM(main_tbl.absent_day) ELSE
                                CASE WHEN main_tbl.is_deduct = True THEN COALESCE(SUM(main_tbl.act_late_days/NULLIF(hap.salary_ded_count_late, 0))::INT, 0) + main_tbl.absent_day ELSE 0 END END)::INT, 0) AS no_absence,
                    COALESCE((CASE WHEN main_tbl.is_deduct = False THEN SUM(main_tbl.act_late_days) ELSE
                                CASE WHEN main_tbl.is_deduct = True THEN COALESCE(SUM(main_tbl.act_late_days/NULLIF(hap.salary_ded_count_late, 0))::INT, 0) ELSE 0 END END)::INT, 0) AS actual_late_count,
                    COALESCE(SUM(CASE WHEN main_tbl.is_deduct = False THEN main_tbl.early_out ELSE
                                 CASE WHEN main_tbl.is_deduct = True THEN main_tbl.early_out/NULLIF(hap.salary_ded_count_early_out, 0) ELSE 0 END END), 0)::INT AS actual_diff_count,
                    COALESCE(SUM(main_tbl.act_late_days), 0)::INT AS late_days,
                    COALESCE(SUM(main_tbl.early_out), 0)::INT AS early_days,
                    (SELECT COUNT(hld.id) AS unpaid_leave_days
                    FROM hr_leave hl
                    JOIN hr_leave_details hld ON hld.leave_id = hl.id
                    JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
                    WHERE hl.state='validate' AND hlt.type_code = 'LWP' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}' AND hl.employee_id = main_tbl.emp_id),
                    (SELECT COUNT(hld.id) AS leave_days
                    FROM hr_leave hl
                    JOIN hr_leave_details hld ON hld.leave_id = hl.id
                    JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
                    WHERE hl.state='validate' AND hlt.type_code != 'LWP' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}' AND hl.employee_id = main_tbl.emp_id),
                    COALESCE(SUM(main_tbl.act_late_days/NULLIF(hap.salary_ded_count_late, 0)), 0)::INT AS deduct_abs
                    FROM (
                        SELECT hre.id AS emp_id, hre.name AS emp_name, hre.id_card_no AS old_emp_id, hre.device_user_id AS device_id, hre.work_location_id AS work_loc_id, hc.att_policy_id, {5} AS is_deduct,
                        COALESCE(SUM(CASE WHEN easl.late_in > 0 THEN 1 ELSE 0 END), 0) AS act_late_days,
                        COALESCE(SUM(CASE WHEN easl.status = 'ab' THEN 1 ELSE 0 END), 0) AS absent_day,
                        COALESCE(SUM(CASE WHEN easl.pl_sign_in > 0 AND easl.status IS NULL THEN 1 ELSE 0 END), 0) AS present_day,
                        COALESCE(SUM(CASE WHEN easl.diff_time > 0 AND (easl.status IS NULL OR easl.status IN ('weekend', 'ph', 'leave')) THEN 1 ELSE 0 END), 0) AS early_out,
                        COALESCE(SUM(CASE WHEN easl.status in ('ab', 'leave') OR easl.status IS NULL THEN 1 ELSE 0 END), 0) AS no_of_days,
                        COALESCE(SUM(CASE WHEN easl.status in ('ab', 'leave', 'weekend', 'ph') OR easl.status IS NULL THEN 1 ELSE 0 END), 0) AS no_of_days_w
                        FROM hr_employee hre
                        JOIN hr_contract hc ON hc.employee_id = hre.id
                        JOIN employee_attendance_sheet_line easl ON easl.employee_id = hre.id
                        WHERE hc.state = 'open' AND hre.active = true
                        AND DATE(easl.date) BETWEEN '{0}' AND '{1}'
                     	{2} {3} {4} {6}
                        GROUP BY hre.id, hc.att_policy_id
                        ORDER BY hre.name
                    ) main_tbl
                    LEFT JOIN stock_location sl ON sl.id = main_tbl.work_loc_id
                    LEFT JOIN hr_attendance_policy hap ON hap.id = main_tbl.att_policy_id
                    GROUP BY main_tbl.emp_id,main_tbl.emp_name,main_tbl.old_emp_id, main_tbl.device_id, main_tbl.work_loc_id,
                    main_tbl.act_late_days, main_tbl.absent_day, sl.name, main_tbl.is_deduct
                    ORDER BY main_tbl.old_emp_id, main_tbl.emp_name
                    """.format(start_date, end_date, work_loc_filter, dept_filter, emp_filter, deductFilter, report_type_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        att_sql = """
                    SELECT main_tbl.emp_id, main_tbl.emp_name, main_tbl.date, EXTRACT(DAY FROM (main_tbl.date)) AS day,
                         CASE WHEN main_tbl.status IS NULL AND main_tbl.late_in > 0 AND main_tbl.punch_count = 1 THEN 'LO' ELSE 
                         CASE WHEN main_tbl.punch_count = 1 THEN
                         (CASE WHEN main_tbl.status in ('weekend', 'ph') AND main_tbl.worked_hours > 0 AND hap.work_day_without_week_ph = True AND main_tbl.ovt_flag ='1' THEN 'OT' ELSE 'O' END) ELSE
                         CASE WHEN main_tbl.status IS NULL AND main_tbl.diff_time = 0 AND main_tbl.late_in = 0 THEN 'P' ELSE 
                         CASE WHEN main_tbl.status = 'ab' THEN 'A' ELSE
                         CASE WHEN main_tbl.status in ('weekend', 'ph') AND main_tbl.worked_hours > 0 AND hap.work_day_without_week_ph = False THEN 'P' ELSE
                         CASE WHEN main_tbl.status in ('weekend', 'ph') AND main_tbl.worked_hours > 0 AND hap.work_day_without_week_ph = True AND main_tbl.ovt_flag ='1' THEN 'OT' ELSE
                         CASE WHEN main_tbl.status = 'weekend' AND (main_tbl.worked_hours = 0 OR main_tbl.worked_hours IS NULL) THEN 'W' ELSE
                         CASE WHEN main_tbl.status = 'ph' AND (main_tbl.worked_hours = 0 OR main_tbl.worked_hours IS NULL) THEN 'PH' ELSE
                         CASE WHEN main_tbl.status = 'leave' THEN leave_tbl.leave_code ELSE
                         CASE WHEN main_tbl.status IS NULL AND main_tbl.diff_time > 0 AND main_tbl.late_in > 0 THEN 'LE' ELSE 
                         CASE WHEN main_tbl.status IS NULL AND main_tbl.late_in > 0 THEN 'L' ELSE 
                         
                         CASE WHEN main_tbl.status IS NULL AND main_tbl.diff_time > 0 THEN 'E' ELSE ''
                         END END END END END END END END END END END END AS status
                    FROM(
                        SELECT tbl1.employee_id AS emp_id, hre.name AS emp_name, hre.id_card_no AS old_emp_id, hc.att_policy_id, tbl1.date, tbl1.day, tbl1.worked_hours, tbl1.late_in, tbl1.diff_time, tbl1.overtime, tbl1.status, tbl1.punch_count, tbl1.ovt_flag
                        FROM (
                            SELECT eatsl.employee_id, eatsl.date, eatsl.day, eatsl.worked_hours, eatsl.late_in, eatsl.diff_time, eatsl.overtime, eatsl.status, eatsl.punch_count, eatsl.ovt_flag
                            FROM employee_attendance_sheet_line eatsl
                            WHERE DATE(date) BETWEEN '{0}' AND '{1}'
                            GROUP BY eatsl.employee_id, eatsl.date, eatsl.day, eatsl.worked_hours, eatsl.late_in, eatsl.diff_time, eatsl.overtime, eatsl.status, eatsl.punch_count, eatsl.ovt_flag
                            ORDER BY eatsl.employee_id, eatsl.date, eatsl.day
                        ) tbl1
                        LEFT JOIN hr_employee hre ON hre.id = tbl1.employee_id
                        LEFT JOIN hr_contract hc ON hc.id = hre.contract_id
                        WHERE hc.state = 'open'
                     	{2} {3} {4} {8}
                        ORDER BY hre.name, tbl1.date
                    ) main_tbl
                    LEFT JOIN (
                        SELECT hld.leave_date, hl.employee_id, hlt.name AS leave_name, hlt.type_code AS leave_code
                        FROM hr_leave hl
                        JOIN hr_leave_details hld ON hld.leave_id = hl.id
                        JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
                        WHERE hl.state='validate' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}'
                     	{5} {6} {7}
                        ORDER BY hld.leave_date, hl.employee_id
                    ) leave_tbl ON leave_tbl.leave_date = main_tbl.date AND leave_tbl.employee_id = main_tbl.emp_id
                    LEFT JOIN hr_attendance_policy hap ON hap.id = main_tbl.att_policy_id
                    ORDER BY main_tbl.old_emp_id, main_tbl.emp_name, main_tbl.date
                    """.format(start_date, end_date, work_loc_filter, dept_filter, emp_filter, work_loc_filter2,
                               dept_filter2, emp_filter2, report_type_filter)
        self.env.cr.execute(att_sql)
        att_res = self.env.cr.dictfetchall()

        # emp_ids = self.env['hr.employee'].sudo().search(domain)
        #
        # att_res = []
        #
        # for emp in emp_ids:
        #     try:
        #         att = self.get_att(start_date, end_date, emp, emp.contract_id.att_policy_id)
        #     except:
        #         continue
        #     emp_id = emp
        #     for i in att['att_line']:
        #         days = str(datetime.strptime(i['date'], '%Y-%m-%d').day)
        #         att_status = ''
        #
        #         if i['status'] == '' and i['diff_time'] == 0 and i['late_in'] == 0:
        #             att_status = 'P'
        #         elif i['status'] == 'ab':
        #             att_status = 'A'
        #         elif i['status'] in ('weekend', 'ph') and i['worked_hours'] != 0:
        #             att_status = 'OT'
        #         elif i['status'] == 'weekend' and i['worked_hours'] == 0:
        #             att_status = 'W'
        #         elif i['status'] == 'ph' and i['worked_hours'] == 0:
        #             att_status = 'PH'
        #         elif i['status'] == 'leave':
        #             att_status = 'CL'
        #         elif i['status'] == '' and i['late_in'] > 0 and i['diff_time'] > 0:
        #             att_status = 'LE'
        #         elif i['status'] == '' and i['late_in'] > 0:
        #             att_status = 'L'
        #         elif i['status'] == '' and i['diff_time'] > 0:
        #             att_status = 'E'
        #         else:
        #             att_status = ''
        #
        #         vals = {
        #             'emp_id': emp_id.id,
        #             'days': days,
        #             'att': att_status,
        #             'no_of_days': att['no_of_days'],
        #             'no_presence': att['no_presence'],
        #             'no_absence': att['no_absence'],
        #             'actual_diff_count': att['actual_diff_count'],
        #             'actual_late_count': att['actual_late_count'],
        #
        #         }
        #         att_res.append(vals)

        data_list = []

        # master data - master sql data and attendance data list
        for rec in data_res:
            vals = {
                'emp_id': rec['emp_id'],
                'emp_name': rec['emp_name'],
                'old_emp_id': rec['old_emp_id'],
                'loc_name': rec['loc_name'],
                'device_id': rec['device_id'],
                'work_days': rec['no_of_days'],
                'present_days': rec['no_presence'] if not self.is_deducted else (rec['no_presence'] - rec['unpaid_leave_days']),
                'absent_days': rec['no_absence'],
                'late_days': rec['late_days'],
                'early_out': rec['early_days'],
                'leave_days': rec['leave_days'],
                'unpaid_leave_days': rec['unpaid_leave_days'],
                'att_day_list': copy.deepcopy(att_day_list)
            }
            data_list.append(vals)

        # updating attendance info
        for rec in data_list:  # master data loop
            emp_id = rec['emp_id']
            att_day_list = rec['att_day_list']
            att_dict = att_day_list[0]
            for rec2 in att_res:  # attendance data loop
                att_emp_id = rec2['emp_id']
                days = str(int(rec2['day'])).zfill(2)
                att = rec2['status']

                # checking whether attendance employee id and master data employee id matches
                if att_emp_id == emp_id:
                    # rec['work_days'] = rec2['no_of_days']
                    # rec['present_days'] = rec2['no_presence']
                    # rec['absent_days'] = rec2['no_absence']
                    # rec['late_days'] = rec2['actual_late_count']
                    # rec['early_out'] = rec2['actual_diff_count']

                    for j in att_dict:  # attendance list loop
                        # checking whether leave type list sequence and leave sequence from leave sql matches
                        if str(j[-2:]) == days:
                            # updating attendance list in master data
                            att_dict[str(j)] = att
                            break

        leave_type_obj = self.env['hr.leave.type'].search([('type_code', '!=', ''), ('year', '=', year)], order='type_code ASC')
        leave_type_names = ",".join(['{0}="{1}"'.format(rec.name, rec.type_code) for rec in leave_type_obj])
        data = {
            'model': "daily.attendance.statistic.report.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'month': dict(self._fields['month'].selection).get(month),
            'year': year,
            'work_location_name': work_location_name,
            'report_type': dict(self._fields['report_type'].selection).get(report_type),
            'dept_name': dept_name,
            'leave_type_names': leave_type_names,
            'day_list': day_list,
            'week_days': week_days
        }
        return data

    # def daily_attendance_statistic_report_sql_sheet(self, year, month, work_location_id, department_id, employee_id):
    #     m = int(month)
    #     y = int(year)
    #     ndays = monthrange(y, m)[1]
    #     start_date = date(y, m, 1)
    #     end_date = date(y, m, ndays)
    #
    #     delta = (end_date - start_date).days + 1
    #
    #     date_list = [(start_date + timedelta(days=i)) for i in range(delta)]
    #
    #     day_list = [i.day for i in date_list]
    #
    #     week_days = []
    #
    #     for rec in date_list:
    #         if rec.weekday() == 0:
    #             week_days.append('Mon')
    #         elif rec.weekday() == 1:
    #             week_days.append('Tue')
    #         elif rec.weekday() == 2:
    #             week_days.append('Wed')
    #         elif rec.weekday() == 3:
    #             week_days.append('Thu')
    #         elif rec.weekday() == 4:
    #             week_days.append('Fri')
    #         elif rec.weekday() == 5:
    #             week_days.append('Sat')
    #         else:
    #             week_days.append('Sun')
    #
    #     att_day_list = [{str(rec): '' for rec in day_list}]
    #
    #     work_loc_filter = ""
    #     dept_filter = ""
    #     emp_filter = ""
    #     work_location_name = "All"
    #     dept_name = "All"
    #     domain = []
    #
    #     if work_location_id:
    #         domain += [('work_location_id', '=', work_location_id.id)]
    #         work_loc_filter = "AND hre.work_location_id = %s" % work_location_id.id
    #         work_location_name = work_location_id.display_name
    #
    #     if department_id:
    #         domain += [('department_id', '=', department_id.id)]
    #         dept_filter = "AND hre.department_id = %s" % department_id.id
    #         dept_name = department_id.display_name
    #
    #     if employee_id:
    #         domain += [('id', '=', employee_id.id)]
    #         emp_filter = "AND hre.id = %s" % employee_id.id
    #
    #     data_sql = """
    #                 SELECT main_tbl.emp_id, main_tbl.emp_name, main_tbl.old_emp_id, main_tbl.loc_name, main_tbl.device_id, COALESCE(ats.no_of_days, 0) AS work_days,
    #                 COALESCE(ats.no_presence, 0) AS present_days, COALESCE(ats.no_absence, 0) AS absent_days, COALESCE(ats.actual_late_count, 0) AS late_days,
    #                 COALESCE(ats.actual_diff_count, 0) AS early_out,
    #                 (SELECT COUNT(hld.id) AS leave_days
    #                 FROM hr_leave hl
    #                 JOIN hr_leave_details hld ON hld.leave_id = hl.id
    #                 WHERE hl.state='validate' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}' AND hl.employee_id = ats.employee_id)
    #                 FROM(
    #                     SELECT emp_tbl.emp_id, emp_tbl.em_name AS emp_name, emp_tbl.old_emp_id AS old_emp_id, stl.name AS loc_name, emp_tbl.device_id
    #                     FROM (
    #                         SELECT hre.id AS emp_id, hre.work_location_id AS work_location_id, hre.id_card_no AS old_emp_id, hre.name AS em_name, hre.device_user_id AS device_id
    #                         FROM hr_employee hre
    #                         JOIN hr_contract hc ON hc.employee_id = hre.id
    #                         WHERE hc.state='open' {2} {3} {4}
    #                     ) emp_tbl
    #                     LEFT JOIN stock_location stl ON stl.id = emp_tbl.work_location_id
    #                 ) main_tbl
    #                 JOIN attendance_sheet ats ON ats.employee_id = main_tbl.emp_id
    #                 WHERE ats.state='done' AND DATE(ats.date_to) BETWEEN '{0}' AND '{1}'
    #                 ORDER BY main_tbl.old_emp_id, main_tbl.emp_name
    #                 """.format(start_date, end_date, work_loc_filter, dept_filter, emp_filter)
    #     self.env.cr.execute(data_sql)
    #     data_res = self.env.cr.dictfetchall()
    #
    #     att_sql = """
    #                 SELECT ats.employee_id AS emp_id, EXTRACT(DAY FROM atsl.date) AS days,
    #                     CASE WHEN (atsl.status IS NULL AND atsl.diff_time = 0 AND atsl.late_in = 0) THEN 'P' ELSE
    #                     CASE WHEN atsl.status='ab' THEN 'A' ELSE
    #                     CASE WHEN (atsl.status IN ('weekend', 'ph') AND atsl.worked_hours IS NOT NULL) THEN 'OT' ELSE
    #                     CASE WHEN atsl.status='weekend' AND atsl.worked_hours IS NULL THEN 'W' ELSE
    #                     CASE WHEN atsl.status='ph' AND atsl.worked_hours IS NULL THEN 'PH' ELSE
    #                     CASE WHEN atsl.status='leave' THEN 'CL' ELSE
    #                     CASE WHEN (atsl.status IS NULL AND atsl.late_in > 0 AND atsl.diff_time > 0) THEN 'LE' ELSE
    #                     CASE WHEN (atsl.status IS NULL AND atsl.late_in > 0) THEN 'L' ELSE
    #                     CASE WHEN (atsl.status IS NULL AND atsl.punch_count = 1) THEN 'O' ELSE
    #                     CASE WHEN (atsl.status IS NULL AND atsl.diff_time > 0) THEN 'E' ELSE ''
    #                     END END END END END END END END END END AS att
    #                 FROM attendance_sheet ats
    #                 JOIN attendance_sheet_line atsl ON atsl.att_sheet_id = ats.id
    #                 WHERE ats.state='done' AND DATE(ats.date_to) BETWEEN '{0}' AND '{1}'
    #                 AND ats.employee_id IN (
    #                     SELECT hre.id AS emp_id
    #                     FROM hr_employee hre
    #                     JOIN hr_contract hc ON hc.employee_id = hre.id
    #                  	{2} {3} {4}
    #                 )
    #                 ORDER BY ats.employee_id, EXTRACT(DAY FROM atsl.date)
    #                 """.format(start_date, end_date, work_loc_filter, dept_filter, emp_filter)
    #     self.env.cr.execute(att_sql)
    #     att_res = self.env.cr.dictfetchall()
    #
    #     data_list = []
    #
    #     # master data - master sql data and attendance data list
    #     for rec in data_res:
    #         vals = {
    #             'emp_id': rec['emp_id'],
    #             'emp_name': rec['emp_name'],
    #             'old_emp_id': rec['old_emp_id'],
    #             'loc_name': rec['loc_name'],
    #             'device_id': rec['device_id'],
    #             'work_days': rec['work_days'],
    #             'present_days': rec['present_days'],
    #             'absent_days': rec['absent_days'],
    #             'late_days': rec['late_days'],
    #             'early_out': rec['early_out'],
    #             'leave_days': rec['leave_days'],
    #             'att_day_list': copy.deepcopy(att_day_list)
    #         }
    #         data_list.append(vals)
    #
    #     # updating attendance info
    #     for rec in data_list:  # master data loop
    #         emp_id = rec['emp_id']
    #         att_day_list = rec['att_day_list']
    #         att_dict = att_day_list[0]
    #         for rec2 in att_res:  # attendance data loop
    #             att_emp_id = rec2['emp_id']
    #             days = str(int(rec2['days']))
    #             att = rec2['att']
    #
    #             # checking whether attendance employee id and master data employee id matches
    #             if att_emp_id == emp_id:
    #
    #                 for j in range(1, len(att_dict)+1):  # attendance list loop
    #
    #                     # checking whether leave type list sequence and leave sequence from leave sql matches
    #                     if str(j) == days:
    #                         # updating attendance list in master data
    #                         att_dict[str(j)] = att
    #                         break
    #
    #     leave_type_obj = self.env['hr.leave.type'].search([('type_code', '!=', ''), ('year', '=', year)], order='type_code ASC')
    #     leave_type_names = ",".join(['{0}="{1}"'.format(rec.name, rec.type_code) for rec in leave_type_obj])
    #
    #     data = {
    #         'model': "daily.attendance.statistic.report.wizard",
    #         'form': self.read()[0],
    #         'csr': data_list,
    #         'month': dict(self._fields['month'].selection).get(month),
    #         'year': year,
    #         'work_location_name': work_location_name,
    #         'dept_name': dept_name,
    #         'leave_type_names': leave_type_names,
    #         'day_list': day_list,
    #         'week_days': week_days
    #     }
    #     return data