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


class AttendanceSummaryReportWizard(models.TransientModel):
    _name = "attendance.summary.report.wizard"
    _description = "Attendance Summary Report Wizard"

    file_data = fields.Binary('Attendance Summary Report Wizard')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    # year = fields.Selection(get_years(), string='Year', dafault='10', required=True)
    department_id = fields.Many2one('hr.department', string='Department')
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location',
                                       default=lambda self: self._get_work_loc(),
                                       domain=lambda self: self._set_domain_work_loc())
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    # month = fields.Selection([
    #     ('01', 'January'),
    #     ('02', 'February'),
    #     ('03', 'March'),
    #     ('04', 'April'),
    #     ('05', 'May'),
    #     ('06', 'June'),
    #     ('07', 'July'),
    #     ('08', 'August'),
    #     ('09', 'September'),
    #     ('10', 'October'),
    #     ('11', 'November'),
    #     ('12', 'December'),
    # ], string='Month', required=True)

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

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    # def _get_float_from_time(self, time):
    #     str_time = datetime.strftime(time, "%H:%M")
    #     split_time = [int(n) for n in str_time.split(":")]
    #     float_time = split_time[0] + split_time[1] / 60.0
    #     return float_time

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

    def attendance_summary_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        department_id = self.department_id
        work_location_id = self.work_location_id

        # get data from sql
        data = self.attendance_summary_report_sql(start_date, end_date, department_id, work_location_id)

        start_date = datetime.strptime(str(data['form']['start_date']), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(data['form']['end_date']), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Attendance Summary Report (%s - %s).xlsx" % (start_date, end_date)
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

        if data['work_loc_name'] == 'All':
            summary_sheet = workbook.add_worksheet('Branch Summary')

            summary_sheet.merge_range(0, 0, 0, 11, "{0}".format(data['form']['company_id'][1]), format0)
            summary_sheet.merge_range(1, 0, 1, 11, "Attendance Summary Report", format0)
            summary_sheet.merge_range(2, 0, 2, 5, 'From Date: {0}'.format(start_date), format1)
            summary_sheet.merge_range(2, 6, 2, 11, 'Branch: {0}'.format(data['work_loc_name']), format1)
            summary_sheet.merge_range(3, 0, 3, 5, 'To Date: {0}'.format(end_date), format1)
            summary_sheet.merge_range(3, 6, 3, 11, 'Department: {0}'.format(data['dept_name']), format1)

            summary_sheet.write(4, 0, 'Sl.', format2)
            summary_sheet.write(4, 1, 'Branch', format2)
            summary_sheet.write(4, 2, 'Total Employee', format2)
            summary_sheet.write(4, 3, 'Present', format2)
            summary_sheet.write(4, 4, 'Absent', format2)
            summary_sheet.write(4, 5, 'Weekend', format2)
            summary_sheet.write(4, 6, 'Late', format2)
            summary_sheet.write(4, 7, 'Early', format2)
            summary_sheet.write(4, 8, 'Leave', format2)
            summary_sheet.write(4, 9, 'Overtime', format2)
            summary_sheet.write(4, 10, 'Manual Att.', format2)
            summary_sheet.write(4, 11, 'Remarks', format2)

            sum_sl_no = 1
            total_emp = 0
            total_present_days = 0
            total_absent_days = 0
            total_weekend_days = 0
            total_late_days = 0
            total_early_out = 0
            total_leave_days = 0
            total_ovetime_days = 0
            total_manual_att = 0

            summary_row = 5
            summary_col = 0

            for line in data['csr']:
                for line2 in line:
                    loc_id = line[line2][0]['work_location_id']

                    summary_sheet.write(summary_row, 0, sum_sl_no, format1)
                    summary_sheet.write(summary_row, summary_col + 1, line[line2][0]['loc_name'], format1)
                    summary_sheet.write(summary_row, summary_col + 2, len(line[line2]), format2)
                    total_emp = total_emp + len(line[line2])
                    summary_sheet.write(summary_row, summary_col + 3,
                                        sum(x['present_day'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_present_days = total_present_days + sum(x['present_day'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 4,
                                        sum(x['absent_day'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_absent_days = total_absent_days + sum(x['absent_day'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 5,
                                        sum(x['weekend'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_weekend_days = total_weekend_days + sum(x['weekend'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 6,
                                        sum(x['late_day'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_late_days = total_late_days + sum(x['late_day'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 7,
                                        sum(x['early_out'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_early_out = total_early_out + sum(x['early_out'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 8,
                                        sum(x['leave_days'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_leave_days = total_leave_days + sum(x['leave_days'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 9,
                                        sum(x['ot_days'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_ovetime_days = total_ovetime_days + sum(x['ot_days'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 10,
                                        sum(x['manual_att'] for x in line[line2] if x['work_location_id'] == loc_id),
                                        format2)
                    total_manual_att = total_manual_att + sum(x['manual_att'] for x in line[line2] if x['work_location_id'] == loc_id)
                    summary_sheet.write(summary_row, summary_col + 11, '', format2)

                    sum_sl_no = sum_sl_no + 1
                    summary_row = summary_row + 1

            summary_final_row = summary_row
            summary_final_col = 0
            summary_sheet.merge_range(summary_final_row, summary_final_col, summary_final_row, summary_final_col + 1, 'Total', format7)
            summary_sheet.write(summary_final_row, summary_final_col + 2, total_emp, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 3, total_present_days, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 4, total_absent_days, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 5, total_weekend_days, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 6, total_late_days, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 7, total_early_out, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 8, total_leave_days, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 9, total_ovetime_days, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 10, total_manual_att, format9)
            summary_sheet.write(summary_final_row, summary_final_col + 11, None, format9)

        for line in data['csr']:
            for line2 in line:
                sheet = workbook.add_worksheet(line[line2][0]['loc_name'])
                sheet.merge_range(0, 0, 0, 12, "{0}".format(data['form']['company_id'][1]), format0)
                sheet.merge_range(1, 0, 2, 12,
                                  "Attendance Summary Report (%s - %s)" % (start_date, end_date),
                                  format0)

                sheet.merge_range(3, 0, 3, 5, 'Branch: {0}'.format(line[line2][0]['loc_name']), format1)
                sheet.merge_range(3, 6, 3, 12, 'Department Name: {0}'.format(data['dept_name']), format3)

                sheet.merge_range(4, 0, 4, 1, 'Total Employee', format2)
                sheet.merge_range(4, 2, 4, 3, 'Total Present', format2)
                sheet.merge_range(4, 4, 4, 5, 'Total Absent', format2)
                sheet.write(4, 6, 'Total Weekend', format2)
                sheet.write(4, 7, 'Total Late', format2)
                sheet.write(4, 8, 'Total Early Out', format2)
                sheet.write(4, 9, 'Total Leave', format2)
                sheet.write(4, 10, 'Total Overtime', format2)
                sheet.write(4, 11, 'Total Manual Att.', format2)
                sheet.write(4, 12, 'Remarks', format2)

                loc_id = line[line2][0]['work_location_id']

                sheet.merge_range(5, 0, 5, 1, len(line[line2]), format2)
                sheet.merge_range(5, 2, 5, 3,
                                  sum(x['present_day'] for x in line[line2] if x['work_location_id'] == loc_id),
                                  format2)
                sheet.merge_range(5, 4, 5, 5,
                                  sum(x['absent_day'] for x in line[line2] if x['work_location_id'] == loc_id),
                                  format2)
                sheet.write(5, 6,
                            sum(x['weekend'] for x in line[line2] if x['work_location_id'] == loc_id),
                            format2)
                sheet.write(5, 7,
                            sum(x['late_day'] for x in line[line2] if x['work_location_id'] == loc_id),
                            format2)
                sheet.write(5, 8,
                            sum(x['early_out'] for x in line[line2] if x['work_location_id'] == loc_id),
                            format2)
                sheet.write(5, 9,
                            sum(x['leave_days'] for x in line[line2] if x['work_location_id'] == loc_id),
                            format2)
                sheet.write(5, 10,
                            sum(x['ot_days'] for x in line[line2] if x['work_location_id'] == loc_id),
                            format2)
                sheet.write(5, 11,
                                  sum(x['manual_att'] for x in line[line2] if x['work_location_id'] == loc_id), format2)
                sheet.write(5, 12, '', format2)

                sheet.write(7, 0, 'Employee ID', format2)
                sheet.write(7, 1, 'Employee Name', format2)
                sheet.write(7, 2, 'Department', format2)
                sheet.write(7, 3, 'Designation', format2)
                sheet.write(7, 4, 'Present', format2)
                sheet.write(7, 5, 'Absent', format2)
                sheet.write(7, 6, 'Weekend', format2)
                sheet.write(7, 7, 'Late', format2)
                sheet.write(7, 8, 'Early Out', format2)
                sheet.write(7, 9, 'Leave', format2)
                sheet.write(7, 10, 'Overtime', format2)
                sheet.write(7, 11, 'Manual Att.', format2)
                sheet.write(7, 12, 'Remarks', format2)

                row = 8
                col = 0

                for line3 in line[line2]:
                    sheet.write(row, col, line3['emp_id_card'], format5)
                    sheet.write(row, col + 1, line3['employee_name'], format5)
                    sheet.write(row, col + 2, line3['dept_name'], format5)
                    sheet.write(row, col + 3, line3['designation'], format5)
                    sheet.write(row, col + 4, line3['present_day'], format5)
                    sheet.write(row, col + 5, line3['absent_day'], format5)
                    sheet.write(row, col + 6, line3['weekend'], format5)
                    sheet.write(row, col + 7, line3['late_day'], format5)
                    sheet.write(row, col + 8, line3['early_out'], format5)
                    sheet.write(row, col + 9, line3['leave_days'], format5)
                    sheet.write(row, col + 10, line3['ot_days'], format5)
                    sheet.write(row, col + 11, line3['manual_att'], format5)
                    sheet.write(row, col + 12, '', format5)

                    row = row + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Attendance Summary Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=attendance.summary.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def attendance_summary_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        department_id = self.department_id
        work_location_id = self.work_location_id

        # get data from sql
        data = self.attendance_summary_report_sql(start_date, end_date, department_id, work_location_id)

        return self.env.ref(
            'custom_hr_report.employee_attendance_summary_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                                   data=data)

    def attendance_summary_report_sql(self, start_date, end_date, department_id, work_location_id):
        dept_filter = ""
        work_loc_filter = ""
        dept_name = "All"
        work_location_name = "All"
        domain = []

        if department_id:
            dept_filter = "AND hre.department_id = %s" % department_id.id
            # domain += [('department_id', '=', department_id.id)]
            dept_name = department_id.display_name

        if work_location_id:
            work_loc_filter = "AND hre.work_location_id = %s" % work_location_id.id
            # domain += [('work_location_id', '=', work_location_id.id)]
            work_location_name = work_location_id.display_name

        # emp_ids = self.env['hr.employee'].sudo().search(domain)

        data_sql = """
                    SELECT hre.id AS emp_id, hre.name AS employee_name, COALESCE(hre.id_card_no, '') AS emp_id_card, hre.department_id AS department_id, hd.name AS dept_name, 
                    hre.job_id AS job_id, hj.name AS designation, COALESCE(hre.work_location_id, 100000) AS work_location_id, COALESCE(sl.name, '') AS loc_name, hc.att_policy_id,
                    COALESCE(SUM(CASE WHEN (easl.pl_sign_in > 0 AND easl.status IS NULL) OR (easl.status in ('weekend', 'ph') AND easl.worked_hours > 0 AND hap.work_day_without_week_ph = False) THEN 1 ELSE 0 END), 0) AS present_day,
                    COALESCE(SUM(CASE WHEN easl.status = 'ab' THEN 1 ELSE 0 END), 0) AS absent_day,
                    COALESCE(SUM(CASE WHEN easl.late_in > 0 THEN 1 ELSE 0 END), 0) AS late_day,
                    COALESCE(SUM(CASE WHEN easl.diff_time > 0 AND (easl.status IS NULL OR easl.status IN ('weekend', 'ph', 'leave')) THEN 1 ELSE 0 END), 0) AS early_out,
                    COALESCE(SUM(CASE WHEN easl.status = 'leave' THEN 1 ELSE 0 END), 0) AS leave_days,
                    COALESCE(SUM(CASE WHEN easl.status = 'weekend' AND (easl.worked_hours = 0 OR easl.worked_hours IS NULL) THEN 1 ELSE 0 END), 0) AS weekend,
                    COALESCE(SUM(CASE WHEN easl.manual_flag = '1' THEN 1 ELSE 0 END), 0) AS manual_att,
                    COALESCE(SUM(CASE WHEN easl.status in ('ab', 'leave') OR easl.status IS NULL THEN 1 ELSE 0 END), 0) AS total_working_days,
                    COALESCE(SUM(CASE WHEN easl.status in ('ab', 'leave', 'weekend', 'ph') OR easl.status IS NULL THEN 1 ELSE 0 END), 0) AS no_of_days_w,
                    COALESCE(SUM(CASE WHEN easl.status in ('weekend', 'ph') AND (easl.worked_hours > 0) AND hap.work_day_without_week_ph = True THEN 1 ELSE 0 END), 0) AS ot_days
                    FROM employee_attendance_sheet_line easl
                    LEFT JOIN hr_employee hre ON hre.id = easl.employee_id
                    LEFT JOIN hr_contract hc ON hc.employee_id = hre.id
                    LEFT JOIN hr_department hd ON hd.id = hre.department_id
                    LEFT JOIN hr_job hj ON hj.id = hre.job_id
                    LEFT JOIN stock_location sl ON sl.id = hre.work_location_id
                    LEFT JOIN hr_attendance_policy hap ON hap.id = hc.att_policy_id
                    WHERE hc.state = 'open' AND hre.active = true
                    AND DATE(easl.date) BETWEEN '{0}' AND '{1}' {2} {3} 
                    GROUP BY hre.id, hc.att_policy_id, hd.name, hj.name, sl.name
                    ORDER BY hre.name
                    """.format(start_date, end_date, work_loc_filter, dept_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        # data_res = []

        # for emp in emp_ids:
        #     try:
        #         att = self.get_att(start_date, end_date, emp, emp.contract_id.att_policy_id)
        #     except:
        #         continue
        #     emp_id = emp
        #
        #     vals = {
        #         'emp_id': emp_id.id,
        #         'work_location_id': emp_id.work_location_id.id,
        #         'loc_name': emp_id.work_location_id.name or '',
        #         'emp_id_card': emp_id.id_card_no or '',
        #         'employee_name': emp_id.name,
        #         'dept_name': emp_id.department_id.name or '',
        #         'designation': emp_id.job_id.name or '',
        #         'total_working_days': att['no_of_days'],
        #         'present_day': att['no_presence'],
        #         'absent_day': att['no_absence'],
        #         'late_day': att['actual_late_count'],
        #         'leave_days': 0,
        #         'manual_att': 0,
        #     }
        #     data_res.append(vals)

        # for rec in sql_data:
        #     emp_id = rec['emp_id']
        #     leave_days = rec['leave_days']
        #     manual_att = rec['manual_att']
        #     for rec2 in data_res:
        #         data_emp_id = rec2['emp_id']
        #         if data_emp_id == emp_id:
        #             rec2['leave_days'] = leave_days
        #             rec2['manual_att'] = manual_att
        #             break

        # define a fuction for key
        def key_func(k):
            return k['work_location_id']

        data_res = sorted(data_res, key=key_func)

        data_res = sorted(data_res, key=lambda k: (k['loc_name'], k['emp_id_card']))

        data_list = []

        for key, value in groupby(data_res, key_func):
            vals = {
                key: list(value)
            }
            data_list.append(vals)

        data = {
            'model': "attendance.summary.report.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'work_loc_name': work_location_name,
            'dept_name': dept_name,
        }
        return data
