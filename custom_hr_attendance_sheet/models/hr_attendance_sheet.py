import pytz
import math
from datetime import datetime, date, timedelta, time
from dateutil.relativedelta import relativedelta
from odoo import models, fields, tools, api, exceptions, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_date
from odoo.addons.resource.models.resource import float_to_time, HOURS_PER_DAY, \
    make_aware, datetime_to_string, string_to_datetime
from calendar import monthrange

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
TIME_FORMAT = "%H:%M:%S"


class AttendanceSheet(models.Model):
    _name = 'attendance.sheet'
    _inherit = ['mail.thread.cc', 'mail.activity.mixin']
    _description = 'Hr Attendance Sheet'
    _order = "id desc"

    name = fields.Char("Name")
    employee_id = fields.Many2one(comodel_name='hr.employee', string='Employee', index=True,
                                  required=True)
    id_card_no = fields.Char(string="Employee ID", size=20, groups="hr.group_hr_user",
                             related='employee_id.id_card_no')

    manual_reason = fields.Many2one('hr.attendance', string='reason')

    department_id = fields.Many2one(related='employee_id.department_id',
                                    string='Department')
    initial_employment_date = fields.Date(related='employee_id.initial_employment_date', string='Date of Joining')
    is_separated = fields.Boolean(string="Is Separated?", related='employee_id.is_separated')
    separation_date = fields.Date('Separation Date', related='employee_id.separation_date')

    job_id = fields.Many2one('hr.job', string="Designation", related="employee_id.job_id")
    company_id = fields.Many2one('res.company', string='Company', readonly=True,
                                 copy=False, required=True,
                                 default=lambda self: self.env.company,
                                 states={'draft': [('readonly', False)]})
    date_from = fields.Date(string='Date From', readonly=True, required=True, index=True,
                            default=lambda self: fields.Date.to_string(
                                date.today().replace(day=1) - relativedelta(months=1)))
    date_to = fields.Date(string='Date To', readonly=True, required=True, index=True, default=lambda self: fields.Date.to_string(((date.today().replace(day=1) - relativedelta(months=1)) + relativedelta(months=+1, day=1,days=-1))))
    line_ids = fields.One2many(comodel_name='attendance.sheet.line',
                               string='Attendances', readonly=True,
                               inverse_name='att_sheet_id')
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location',
                                       domain=[('is_work_loc', '=', True), ('state', '=', 'done')])
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('done', 'Approved'),
        ('cancel', 'Cancelled'),
    ], default='draft', track_visibility='onchange',
        string='Status', required=True, readonly=True, index=True,
        help=' * The \'Draft\' status is used when a HR user is creating a new  attendance sheet. '
             '\n* The \'Confirmed\' status is used when  attendance sheet is confirmed by HR user.'
             '\n* The \'Approved\' status is used when  attendance sheet is accepted by the HR Manager.')
    no_overtime = fields.Integer(compute="_compute_sheet_total",
                                 string="No. of Overtimes", readonly=True,
                                 store=True)
    tot_overtime = fields.Float(compute="_compute_sheet_total",
                                string="Total Overtime", readonly=True,
                                store=True)
    tot_difftime = fields.Float(compute="_compute_sheet_total",
                                string="Total Diff time Hours", readonly=True,
                                store=True)
    no_difftime = fields.Integer(compute="_compute_sheet_total",
                                 string="No. of Diff Times", readonly=True,
                                 store=True)
    tot_late = fields.Float(compute="_compute_sheet_total",
                            string="Total Late In", readonly=True, store=True)
    no_late = fields.Integer(compute="_compute_sheet_total",
                             string="No. of Lates",
                             readonly=True, store=True)
    no_absence = fields.Integer(compute="_compute_sheet_total",
                                string="No. of Absence Days", readonly=True,
                                store=True)
    no_join_resign_ded_count = fields.Integer(compute="_compute_sheet_total",
                                string="Join/Resign Deduction Days", readonly=True,
                                store=True)

    tot_absence = fields.Float(compute="_compute_sheet_total",
                               string="Total Absence Hours", readonly=True,
                               store=True)
    tot_worked_hour = fields.Float(compute="_compute_sheet_total",
                                   string="Total Late In", readonly=True,
                                   store=True)
    no_presence = fields.Integer(compute="_compute_sheet_total",
                                 string="No. of Presence", readonly=True,
                                 store=True)
    tot_presence = fields.Float(compute="_compute_sheet_total",
                               string="Total Presence Hours", readonly=True,
                               store=True)
    no_leave = fields.Integer(compute="_compute_sheet_total",
                              string="No. of Leave", readonly=True, default=0,
                              store=True)
    no_cl = fields.Integer(compute="_compute_sheet_total",
                            string="No. of CL", readonly=True, default=0, store=True)
    no_ml = fields.Integer(compute="_compute_sheet_total",
                            string="No. of ML", readonly=True, default=0, store=True)
    no_pl = fields.Integer(compute="_compute_sheet_total",
                           string="No. of PL/EL", readonly=True, default=0, store=True, help="Paid Leave or Privilege Leave or Earn Leave")
    no_lwp = fields.Integer(compute="_compute_sheet_total",
                            string="No. of LWP", readonly=True, default=0, store=True)
    no_weekend = fields.Integer(compute="_compute_sheet_total",
                                string="No. of Weekend", readonly=True, default=0,
                                store=True)
    no_ph = fields.Integer(compute="_compute_sheet_total",
                           string="No. of Public Holiday", readonly=True, default=0,
                           store=True)
    # no_leave = fields.Integer(compute="_compute_sheet_total",
    #                              string="No of Leave", readonly=True,
    #                              store=True)
    att_policy_id = fields.Many2one(comodel_name='hr.attendance.policy',
                                    string="Attendance Policy ", required=True)
    payslip_id = fields.Many2one(comodel_name='hr.payslip', string='Payslip')
    payslip_state = fields.Selection(string='Payslip Status', related='payslip_id.state')

    contract_id = fields.Many2one('hr.contract', string='Contract',
                                  readonly=True,
                                  states={'draft': [('readonly', False)]})
    gross_salary = fields.Float(string="Gross Salary", digits=(16, 2))
    basic_salary = fields.Float(string="Basic Salary", digits=(16, 2))
    no_of_calendar_days = fields.Integer(string="No. of Calendar Days", help="Based on End date's month")
    no_of_days = fields.Integer(string="No. of Working Days", help="Based on Date range and policy flag")
    no_of_total_days = fields.Integer(string="No. of Total Days", help="Based on Date range")

    per_day_salary = fields.Float(string="Per Day Salary", digits=(16, 2))
    # per_day_salary_max = fields.Float(string="Per Day Salary (Max)", digits=(16, 2), help="Based on Gross and Total Days")

    actual_late_count = fields.Integer(string="Actual Late Count", readonly=True, store=True)
    actual_diff_count = fields.Integer(string="Actual Early Out Count", readonly=True, store=True)
    actual_abs_count = fields.Integer(string="Actual Absence Count", readonly=True, store=True)

    ot_day_count = fields.Float(string="Actual Overtime Day Count", help="Overtime Day Count")
    ot_daily_allowance = fields.Float(string="Daily Overtime Allowance", help="Daily Overtime Allowance")
    ot_daily_salary = fields.Float(string="Daily Overtime Salary", help="Daily Overtime Salary")

    no_att_bonus = fields.Integer(string="No. of Att. Bonus", default=0, help="No. of Attendance Bonus", compute="_compute_sheet_total", store=True)
    no_extra_allowance = fields.Integer(string="No. of Extra Allowance", default=0, help="No. of Extra Allowance")

    batch_att_sheet_id = fields.Many2one('batch.attendance.sheet', string='Batch Attendance Sheet', readonly=True,
                                         copy=False,
                                         states={'draft': [('readonly', False)], 'confirm': [('readonly', False)]},
                                         ondelete='cascade',
                                         domain="[('company_id', '=', company_id)]")

    def unlink(self):
        for rec in self:
            if any(rec.filtered(lambda rec: rec.state not in ('draft'))):
                raise UserError(_(
                    'You cannot delete an attendance sheet which is confirmed or approved!'))
        return super(AttendanceSheet, self).unlink()

    @api.constrains('date_from', 'date_to')
    def check_date(self):
        for sheet in self:
            emp_sheets = self.env['attendance.sheet'].search(
                [('employee_id', '=', sheet.employee_id.id), ('id', '!=', sheet.id), ('state', '!=', 'cancel')])
            for emp_sheet in emp_sheets:
                if max(sheet.date_from, emp_sheet.date_from) < min(sheet.date_to, emp_sheet.date_to):
                    raise UserError(
                        _("Employee '%s' attendance Sheet already generated during this period. Please pick another date!" % (
                            emp_sheet.employee_id.name)))

    def action_confirm(self):
        self.write({'state': 'confirm'})

    def action_approve(self):
        self.action_create_payslip()
        self.write({'state': 'done'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def action_cancel(self):
        for rec in self:
            rec.payslip_id.action_payslip_cancel()
            rec.state = 'cancel'

    @api.onchange('employee_id', 'date_from', 'date_to')
    def onchange_employee(self):
        if (not self.employee_id) or (not self.date_from) or (not self.date_to):
            return
        employee = self.employee_id
        date_from = self.date_from
        date_to = self.date_to
        self.name = 'Attendance Sheet - %s - %s' % (self.employee_id.name or '',
                                                    format_date(self.env,
                                                                self.date_to,
                                                                date_format="MMMM y"))
        self.work_location_id = employee.work_location_id
        self.company_id = employee.company_id
        contracts = employee._get_contracts(date_from, date_to)
        if not contracts:
            raise ValidationError(
                _('There Is No Valid Contract For Employee %s' % employee.name))
        self.contract_id = contracts[0]
        if not self.contract_id.att_policy_id:
            raise ValidationError(_(
                "Employee %s does not have attendance policy" % employee.name))
        self.att_policy_id = self.contract_id.att_policy_id
        gross_sal = contracts.gross_salary
        basic_sal = contracts.wage
        self.gross_salary = gross_sal
        self.basic_salary = basic_sal
        self.ot_daily_allowance = contracts.ot_daily_allowance

    @api.depends('line_ids.overtime', 'line_ids.diff_time', 'line_ids.late_in', 'line_ids.date','att_policy_id','no_of_total_days')
    def _compute_sheet_total(self):
        """
        Compute Total overtime,late ,absence,diff time and worked hours
        :return:
        """
        for sheet in self:
            # Compute Total Presence
            #presence_lines = sheet.line_ids.filtered(lambda l: l.pl_sign_in > 0 and l.status is False)
            presence_lines = sheet.line_ids.filtered(lambda l: l.status is False)
            sheet.tot_presence = sum([(l.ac_sign_out - l.ac_sign_in) for l in presence_lines])
            sheet.no_presence = len(presence_lines)

            # Compute Total Weekend
            weekend_lines = sheet.line_ids.filtered(lambda l: l.status == 'weekend')
            sheet.no_weekend = len(weekend_lines)

            # Compute Total Public Holiday
            ph_lines = sheet.line_ids.filtered(lambda l: l.status == 'ph')
            sheet.no_ph = len(ph_lines)

            # Compute Total Overtime
            overtime_lines = sheet.line_ids.filtered(lambda l: l.overtime > 0)
            sheet.tot_overtime = sum([l.overtime for l in overtime_lines])
            sheet.no_overtime = len(overtime_lines)
            # Compute Total Late In
            late_lines = sheet.line_ids.filtered(lambda l: l.late_in > 0)
            sheet.tot_late = sum([l.late_in for l in late_lines])
            sheet.no_late = len(late_lines)
            try:
                sheet.actual_late_count = len(late_lines) / sheet.att_policy_id.salary_ded_count_late
            except:
                sheet.actual_late_count = 0
            # Compute Absence
            absence_lines = sheet.line_ids.filtered(
                lambda l: l.status == "ab")
            sheet.tot_absence = sum([l.diff_time for l in absence_lines])
            sheet.no_absence = len(absence_lines)
            leave_lines = sheet.line_ids.filtered(
                lambda l: l.status == "leave")
            sheet.no_leave = len(leave_lines)

            line_days = len(set(sheet.line_ids.mapped('date')))
            if sheet.att_policy_id.is_att_join_resign:
                no_join_resign_ded_count = sheet.no_of_total_days - line_days
            else:
                no_join_resign_ded_count = 0
                if sheet.initial_employment_date:
                    if sheet.initial_employment_date > sheet.date_from and sheet.initial_employment_date <= sheet.date_to:
                        day_cnt_from = (sheet.initial_employment_date - sheet.date_from).days #join date include
                        no_join_resign_ded_count += day_cnt_from

                if sheet.is_separated and sheet.separation_date:
                    if sheet.separation_date > sheet.date_from and sheet.separation_date <= sheet.date_to:
                        day_cnt_to = (sheet.date_to - sheet.separation_date).days + 1 #separation_date date exclude so 1 plus
                        no_join_resign_ded_count += day_cnt_to

            #--------------------
            if no_join_resign_ded_count > 0:
                sheet.no_join_resign_ded_count = no_join_resign_ded_count
            else:
                sheet.no_join_resign_ded_count = 0

                # lwp_count
            if sheet.employee_id and sheet.date_from and sheet.date_to:
                leave_count_sql = """
                            SELECT
                            COALESCE(SUM(CASE WHEN hlt.type_code = 'CL' THEN leave_count ELSE 0 END), 0) AS cl, 
                            COALESCE(SUM(CASE WHEN hlt.type_code = 'ML' THEN leave_count ELSE 0 END), 0) AS ml, 
                            COALESCE(SUM(CASE WHEN hlt.type_code = 'LWP' THEN leave_count ELSE 0 END), 0) AS lwp, 
                            COALESCE(SUM(CASE WHEN hlt.type_code in ('PL','EL') THEN leave_count ELSE 0 END), 0) AS pl 
                            FROM (
                            SELECT hl.holiday_status_id, COUNT(hld.id) AS leave_count
                            FROM hr_leave hl
                            JOIN hr_leave_details hld ON hld.leave_id = hl.id
                            WHERE hl.state='validate' AND DATE(hld.leave_date) BETWEEN '{0}' AND '{1}' AND hl.employee_id = {2}
                            GROUP BY hl.holiday_status_id
                            ) leave_tbl
                            LEFT JOIN hr_leave_type hlt ON hlt.id = leave_tbl.holiday_status_id
                            """.format(sheet.date_from, sheet.date_to, sheet.employee_id.id)
                self.env.cr.execute(leave_count_sql)
                leave_data = self.env.cr.dictfetchall()

                sheet.no_lwp = leave_data[0]['lwp'] if leave_data else 0
                sheet.no_cl = leave_data[0]['cl'] if leave_data else 0
                sheet.no_ml = leave_data[0]['ml'] if leave_data else 0
                sheet.no_pl = leave_data[0]['pl'] if leave_data else 0
            else:
                sheet.no_lwp = 0
                sheet.no_cl = 0
                sheet.no_ml = 0
                sheet.no_pl = 0

            # compute early-out
            diff_lines = sheet.line_ids.filtered(
                lambda l: l.diff_time > 0 and l.status != "ab")
            sheet.tot_difftime = sum([l.diff_time for l in diff_lines])
            sheet.no_difftime = len(diff_lines)
            try:
                sheet.actual_diff_count = len(diff_lines) / sheet.att_policy_id.salary_ded_count_early_out
            except:
                sheet.actual_diff_count = 0

            try:
                sheet.actual_abs_count = len(absence_lines) / sheet.att_policy_id.salary_ded_count_abs
            except:
                sheet.actual_abs_count = 0

            att_bonus_condition_check = []

            if sheet.contract_id.is_att_bonus_allowed:
                if any([sheet.att_policy_id.is_absent_allowed_att_bonus, sheet.att_policy_id.is_leave_allowed_att_bonus, sheet.att_policy_id.is_late_allowed_att_bonus, sheet.att_policy_id.is_diff_allowed_att_bonus]):
                    if sheet.att_policy_id.is_absent_allowed_att_bonus:
                        att_bonus_condition_check.append(sheet.att_policy_id.absent_count_att_bonus >= sheet.no_absence)
                    if sheet.att_policy_id.is_leave_allowed_att_bonus:
                        att_bonus_condition_check.append(sheet.att_policy_id.leave_count_att_bonus >= sheet.no_leave)
                    if sheet.att_policy_id.is_late_allowed_att_bonus:
                        att_bonus_condition_check.append(sheet.att_policy_id.late_count_att_bonus >= sheet.no_late)
                    if sheet.att_policy_id.is_diff_allowed_att_bonus:
                        att_bonus_condition_check.append(sheet.att_policy_id.diff_count_att_bonus >= sheet.no_difftime)
                else:
                    sheet.no_att_bonus = 0
            else:
                sheet.no_att_bonus = 0

            if all(att_bonus_condition_check) and att_bonus_condition_check != []:
                sheet.no_att_bonus = 1
            else:
                sheet.no_att_bonus = 0


            # ---------
            #
            # if sheet.no_absence == 0 and sheet.no_difftime == 0 and sheet.no_late == 0:
            #     sheet.no_att_bonus = 1
            # else:
            #     sheet.no_att_bonus = 0

    def _get_float_from_time(self, time):
        str_time = datetime.strftime(time, "%H:%M")
        split_time = [int(n) for n in str_time.split(":")]
        float_time = split_time[0] + split_time[1] / 60.0
        return float_time

    def get_attendance_intervals(self, employee, day_start, day_end, tz):
        """

        :param employee:
        :param day_start:datetime the start of the day in datetime format
        :param day_end: datetime the end of the day in datetime format
        :return:
        """
        day_start_native = day_start.replace(tzinfo=tz).astimezone(
            pytz.utc).replace(tzinfo=None)
        day_end_native = day_end.replace(tzinfo=tz).astimezone(
            pytz.utc).replace(tzinfo=None)
        res = []
        attendances = self.env['hr.attendance'].sudo().search(
            [('employee_id.id', '=', employee.id),
             ('check_in', '>=', day_start_native),
             ('check_in', '<=', day_end_native)],
            order="check_in")
        for att in attendances:
            check_in = att.check_in
            check_out = att.check_out
            if not check_out:
                continue
            res.append((check_in, check_out, att.manual_flag, att.manual_reason))
        return res

    def _get_emp_leave_intervals(self, emp, start_datetime=None,
                                 end_datetime=None):
        leaves = []
        leave_obj = self.env['hr.leave']
        leave_ids = leave_obj.search([
            ('employee_id', '=', emp.id),
            ('state', '=', 'validate')])

        for leave in leave_ids:
            date_from = leave.date_from
            if end_datetime and date_from > end_datetime:
                continue
            date_to = leave.date_to
            if start_datetime and date_to < start_datetime:
                continue
            leaves.append((date_from, date_to))
        return leaves

    def get_public_holiday(self, date, emp):
        public_holiday = []
        public_holidays = self.env['hr.public.holiday'].sudo().search(
            [('date_from', '<=', date), ('date_to', '>=', date),
             ('state', '=', 'active')])
        for ph in public_holidays:
            if not ph.emp_ids:
                return public_holidays
            if emp.id in ph.emp_ids.ids:
                public_holiday.append(ph.id)
        return public_holiday

    def get_attendancess(self):
        for att_sheet in self:
            att_sheet.line_ids.unlink()
            att_line = self.env["attendance.sheet.line"]
            from_date = att_sheet.date_from
            to_date = att_sheet.date_to
            emp = att_sheet.employee_id
            tz = pytz.timezone(emp.tz)
            if not tz:
                raise exceptions.Warning(
                    "Please add time zone for employee : %s" % emp.name)
            calendar_id = emp.contract_id.resource_calendar_id
            if not calendar_id:
                raise ValidationError(_(
                    'Please add working hours to the %s `s contract ' % emp.name))
            policy_id = att_sheet.att_policy_id
            if not policy_id:
                raise ValidationError(_(
                    'Please add Attendance Policy to the %s `s contract ' % emp.name))

            all_dates = [(from_date + timedelta(days=x)) for x in
                         range((to_date - from_date).days + 1)]
            abs_cnt = 0

            # check in start and end time from attendance policy
            check_in_start = timedelta(hours=int(policy_id.check_in_start),
                                       minutes=(policy_id.check_in_start * 60) % 60, seconds=00)
            check_in_end = timedelta(hours=int(policy_id.check_in_end), minutes=(policy_id.check_in_end * 60) % 60,
                                     seconds=00)

            for day in all_dates:
                day_start = datetime(day.year, day.month, day.day)
                day_end = day_start.replace(hour=23, minute=59,second=59)
                day_str = str(day.weekday())
                date = day.strftime('%Y-%m-%d')
                work_intervals = calendar_id.att_get_work_intervals(day_start,
                                                                    day_end, tz)
                attendance_intervals = self.get_attendance_intervals(emp,
                                                                     day_start,
                                                                     day_end,
                                                                     tz)

                leaves = self._get_emp_leave_intervals(emp, day_start, day_end)
                public_holiday = self.get_public_holiday(date, emp)

                reserved_intervals = []
                overtime_policy = policy_id.get_overtime()
                abs_flag = False
                if work_intervals:
                    if public_holiday:
                        if attendance_intervals:
                            for attendance_interval in attendance_intervals:

                                overtime = attendance_interval[1] - \
                                           attendance_interval[0]
                                float_overtime = overtime.total_seconds() / 3600
                                if float_overtime <= overtime_policy[
                                    'ph_after']:
                                    act_float_overtime = float_overtime = 0
                                else:
                                    act_float_overtime = (float_overtime -
                                                          overtime_policy[
                                                              'ph_after'])
                                    float_overtime = (float_overtime -
                                                      overtime_policy[
                                                          'ph_after']) * \
                                                     overtime_policy['ph_rate']
                                ac_sign_in = pytz.utc.localize(
                                    attendance_interval[0]).astimezone(tz)
                                float_ac_sign_in = self._get_float_from_time(
                                    ac_sign_in)
                                ac_sign_out = pytz.utc.localize(
                                    attendance_interval[1]).astimezone(tz)
                                worked_hours = attendance_interval[1] - \
                                               attendance_interval[0]
                                float_worked_hours = worked_hours.total_seconds() / 3600
                                float_ac_sign_out = float_ac_sign_in + float_worked_hours

                                values = {
                                    'date': date,
                                    'day': day_str,
                                    'ac_sign_in': float_ac_sign_in,
                                    'ac_sign_out': float_ac_sign_out,
                                    'worked_hours': float_worked_hours,
                                    # 'o_worked_hours': float_worked_hours,
                                    'overtime': float_overtime,
                                    'act_overtime': act_float_overtime,
                                    'att_sheet_id': self.id,
                                    'status': 'ph',
                                    'note': _("working on Public Holiday")
                                }
                                att_line.create(values)
                        else:
                            values = {
                                'date': date,
                                'day': day_str,
                                'att_sheet_id': self.id,
                                'status': 'ph',
                            }
                            att_line.create(values)
                    else:
                        for i, work_interval in enumerate(work_intervals):
                            float_worked_hours = 0
                            att_work_intervals = []
                            diff_intervals = []
                            late_in_interval = []
                            diff_time = timedelta(hours=00, minutes=00, seconds=00)
                            late_in = timedelta(hours=00, minutes=00, seconds=00)
                            overtime = timedelta(hours=00, minutes=00, seconds=00)
                            for j, att_interval in enumerate(attendance_intervals):

                                # check in time
                                check_in_time = att_interval[0]

                                # work interval including check in start time from attendance policy
                                work_in_with_check_in_start = (work_interval[0] - check_in_start)

                                # work interval including check in end time from attendance policy
                                work_in_with_check_in_end = (work_interval[0] + check_in_end)

                                if work_in_with_check_in_start < check_in_time < work_in_with_check_in_end:
                                    current_att_interval = att_interval
                                    if i + 1 < len(work_intervals):
                                        next_work_interval = work_intervals[i + 1]
                                        if max(next_work_interval[0], current_att_interval[0]) < min(
                                                next_work_interval[1], current_att_interval[1]):
                                            split_att_interval = (next_work_interval[0], current_att_interval[1])
                                            current_att_interval = (current_att_interval[0], next_work_interval[0])
                                            attendance_intervals[j] = current_att_interval
                                            attendance_intervals.insert(j + 1, split_att_interval)
                                    att_work_intervals.append(current_att_interval)

                                # if (max(work_interval[0], att_interval[0]) < min(work_interval[1], att_interval[1])) and (check_in_time > work_in_with_check_in_start and check_in_time < work_in_with_check_in_end):
                                #     current_att_interval = att_interval
                                #     if i + 1 < len(work_intervals):
                                #         next_work_interval = work_intervals[i + 1]
                                #         if max(next_work_interval[0], current_att_interval[0]) < min(next_work_interval[1], current_att_interval[1]):
                                #             split_att_interval = (next_work_interval[0], current_att_interval[1])
                                #             current_att_interval = (current_att_interval[0],next_work_interval[0])
                                #             attendance_intervals[j] = current_att_interval
                                #             attendance_intervals.insert(j + 1,split_att_interval)
                                #     att_work_intervals.append(current_att_interval)
                                #
                                # # if check-in and check-in before work interval start then present + early out
                                # elif (att_interval[0] < work_interval[0] and att_interval[1] < work_interval[0]) and (check_in_time > work_in_with_check_in_start and check_in_time < work_in_with_check_in_end):
                                #     current_att_interval = att_interval
                                #     if i + 1 < len(work_intervals):
                                #         next_work_interval = work_intervals[i + 1]
                                #         if max(next_work_interval[0], current_att_interval[0]) < min(next_work_interval[1], current_att_interval[1]):
                                #             split_att_interval = (next_work_interval[0], current_att_interval[1])
                                #             current_att_interval = (current_att_interval[0],next_work_interval[0])
                                #             attendance_intervals[j] = current_att_interval
                                #             attendance_intervals.insert(j + 1,split_att_interval)
                                #     att_work_intervals.append(current_att_interval)
                            reserved_intervals += att_work_intervals
                            pl_sign_in = self._get_float_from_time(pytz.utc.localize(work_interval[0]).astimezone(tz))
                            pl_sign_out = self._get_float_from_time(pytz.utc.localize(work_interval[1]).astimezone(tz))
                            pl_sign_in_time = pytz.utc.localize(work_interval[0]).astimezone(tz)
                            pl_sign_out_time = pytz.utc.localize(work_interval[1]).astimezone(tz)
                            ac_sign_in = 0
                            ac_sign_out = 0
                            status = ""
                            note = ""
                            if att_work_intervals:
                                if len(att_work_intervals) > 1:
                                    # print("there is more than one interval for that work interval")
                                    late_in_interval = (work_interval[0], att_work_intervals[0][0])
                                    overtime_interval = (work_interval[1], att_work_intervals[-1][1])
                                    if overtime_interval[1] < overtime_interval[0]:
                                        overtime = timedelta(hours=0, minutes=0, seconds=0)
                                    else:
                                        overtime = overtime_interval[1] - overtime_interval[0]
                                    remain_interval = (att_work_intervals[0][1], work_interval[1])
                                    # print'first remain intervals is',remain_interval
                                    for att_work_interval in att_work_intervals:
                                        float_worked_hours += (att_work_interval[1] - att_work_interval[
                                            0]).total_seconds() / 3600
                                        # print'float worked hors is', float_worked_hours
                                        if att_work_interval[1] <= remain_interval[0]:
                                            continue
                                        if att_work_interval[0] >= remain_interval[1]:
                                            break
                                        if remain_interval[0] < att_work_interval[0] < remain_interval[1]:
                                            diff_intervals.append((remain_interval[0], att_work_interval[0]))
                                            remain_interval = (att_work_interval[1], remain_interval[1])
                                    if remain_interval and remain_interval[0] <= work_interval[1]:
                                        diff_intervals.append((remain_interval[0], work_interval[1]))
                                    ac_sign_in = self._get_float_from_time(
                                        pytz.utc.localize(att_work_intervals[0][0]).astimezone(tz))
                                    ac_sign_out = self._get_float_from_time(
                                        pytz.utc.localize(att_work_intervals[-1][1]).astimezone(tz))
                                    ac_sign_out = ac_sign_in + ((att_work_intervals[-1][1] - att_work_intervals[0][
                                        0]).total_seconds() / 3600)
                                else:
                                    late_in_interval = (work_interval[0], att_work_intervals[0][0])
                                    overtime_interval = (work_interval[1], att_work_intervals[-1][1])
                                    if overtime_interval[1] < overtime_interval[0]:
                                        overtime = timedelta(hours=0, minutes=0, seconds=0)
                                        diff_intervals.append((overtime_interval[1], overtime_interval[0]))
                                    else:
                                        overtime = overtime_interval[1] - overtime_interval[0]
                                    ac_sign_in = self._get_float_from_time(
                                        pytz.utc.localize(att_work_intervals[0][0]).astimezone(tz))
                                    ac_sign_out = self._get_float_from_time(
                                        pytz.utc.localize(att_work_intervals[0][1]).astimezone(tz))
                                    worked_hours = att_work_intervals[0][1] - att_work_intervals[0][0]
                                    float_worked_hours = worked_hours.total_seconds() / 3600
                                    ac_sign_out = ac_sign_in + float_worked_hours
                            else:
                                late_in_interval = []
                                diff_intervals.append((work_interval[0], work_interval[1]))
                                if attendance_intervals:
                                    ac_sign_in = self._get_float_from_time(
                                        pytz.utc.localize(attendance_intervals[0][0]).astimezone(tz))
                                    ac_sign_out = self._get_float_from_time(
                                        pytz.utc.localize(attendance_intervals[-1][1]).astimezone(tz))

                                status = "ab"

                            if diff_intervals:
                                for diff_in in diff_intervals:
                                    if leaves:
                                        status = "leave"
                                        diff_clean_intervals = calendar_id.att_interval_without_leaves(
                                            diff_in, leaves)
                                        for diff_clean in diff_clean_intervals:
                                            diff_time += diff_clean[1] - diff_clean[0]
                                    else:
                                        diff_time += diff_in[1] - diff_in[0]
                            if late_in_interval:
                                if late_in_interval[1] < late_in_interval[0]:
                                    late_in = timedelta(hours=0, minutes=0,
                                                        seconds=0)
                                else:
                                    if leaves:
                                        late_clean_intervals = calendar_id.att_interval_without_leaves(
                                            late_in_interval, leaves)
                                        for late_clean in late_clean_intervals:
                                            late_in += late_clean[1] - late_clean[0]
                                    else:
                                        late_in = late_in_interval[1] - late_in_interval[0]
                            float_overtime = overtime.total_seconds() / 3600
                            if float_overtime <= overtime_policy['wd_after']:
                                act_float_overtime = float_overtime = 0
                            else:
                                act_float_overtime = float_overtime
                                float_overtime = float_overtime * overtime_policy['wd_rate']
                            float_late = late_in.total_seconds() / 3600
                            act_float_late = late_in.total_seconds() / 3600
                            policy_late = policy_id.get_late(float_late)
                            float_diff = diff_time.total_seconds() / 3600
                            if status == 'ab':
                                if not abs_flag:
                                    abs_cnt += 1
                                abs_flag = True

                                act_float_diff = float_diff
                                float_diff = policy_id.get_absence(float_diff, abs_cnt)
                            else:
                                act_float_diff = float_diff
                                float_diff = policy_id.get_diff(float_diff)
                            reason = ''
                            if attendance_intervals:
                                for attendance_interval in attendance_intervals:
                                    if attendance_interval[2] == 1:
                                        reason = attendance_interval[3]
                            values = {
                                'date': date,
                                'day': day_str,
                                'pl_sign_in': pl_sign_in,
                                'pl_sign_out': pl_sign_out,
                                'ac_sign_in': ac_sign_in,
                                'ac_sign_out': ac_sign_out,
                                'late_in': policy_late,
                                'act_late_in': act_float_late,
                                'overtime': float_overtime,
                                'act_overtime': act_float_overtime,
                                'diff_time': float_diff,
                                'act_diff_time': act_float_diff,
                                'status': status,
                                'att_sheet_id': self.id,
                                'note': reason,
                            }
                            att_line.create(values)
                        # out_work_intervals = [x for x in attendance_intervals if
                        #                       x not in reserved_intervals]
                        # if out_work_intervals:
                        #     for att_out in out_work_intervals:
                        #         overtime = att_out[1] - att_out[0]
                        #         ac_sign_in = self._get_float_from_time(pytz.utc.localize(att_out[0]).astimezone(tz))
                        #         ac_sign_out = self._get_float_from_time(pytz.utc.localize(att_out[1]).astimezone(tz))
                        #         float_worked_hours = overtime.total_seconds() / 3600
                        #         ac_sign_out = ac_sign_in + float_worked_hours
                        #         float_overtime = overtime.total_seconds() / 3600
                        #         if float_overtime <= overtime_policy['wd_after']:
                        #             float_overtime = act_float_overtime = 0
                        #         else:
                        #             act_float_overtime = float_overtime
                        #             float_overtime = act_float_overtime * overtime_policy['wd_rate']
                        #         values = {
                        #             'date': date,
                        #             'day': day_str,
                        #             'pl_sign_in': 0,
                        #             'pl_sign_out': 0,
                        #             'ac_sign_in': ac_sign_in,
                        #             'ac_sign_out': ac_sign_out,
                        #             'overtime': float_overtime,
                        #             'worked_hours': float_worked_hours,
                        #             'act_overtime': act_float_overtime,
                        #             'note': _("overtime out of work intervals"),
                        #             'att_sheet_id': self.id
                        #         }
                        #         att_line.create(values)
                else:
                    if attendance_intervals:
                        # print "thats weekend be over time "
                        for attendance_interval in attendance_intervals:
                            overtime = attendance_interval[1] - \
                                       attendance_interval[0]
                            ac_sign_in = pytz.utc.localize(
                                attendance_interval[0]).astimezone(tz)
                            ac_sign_out = pytz.utc.localize(
                                attendance_interval[1]).astimezone(tz)
                            float_overtime = overtime.total_seconds() / 3600
                            if float_overtime <= overtime_policy['we_after']:
                                float_overtime = 0
                                act_float_overtime = 0
                            else:
                                act_float_overtime = float_overtime
                                float_overtime = act_float_overtime * \
                                                 overtime_policy['we_rate']
                            ac_sign_in = pytz.utc.localize(
                                attendance_interval[0]).astimezone(tz)
                            ac_sign_out = pytz.utc.localize(
                                attendance_interval[1]).astimezone(tz)
                            worked_hours = attendance_interval[1] - \
                                           attendance_interval[0]
                            float_worked_hours = worked_hours.total_seconds() / 3600

                            values = {
                                'date': date,
                                'day': day_str,
                                'ac_sign_in': self._get_float_from_time(
                                    ac_sign_in),
                                'ac_sign_out': self._get_float_from_time(
                                    ac_sign_out),
                                'overtime': float_overtime,
                                'act_overtime': act_float_overtime,
                                'worked_hours': float_worked_hours,
                                'att_sheet_id': self.id,
                                'status': 'weekend',
                                'note': _("working in weekend")
                            }
                            att_line.create(values)
                    else:
                        values = {
                            'date': date,
                            'day': day_str,
                            'att_sheet_id': self.id,
                            'status': 'weekend',
                            'note': '',
                        }
                        att_line.create(values)

            # no_of_days = len(att_sheet.line_ids.filtered(lambda l: l.status not in ("weekend", "ph")))
            no_of_total_days = 0
            if att_sheet.date_from and att_sheet.date_to:
                no_of_total_days = (att_sheet.date_to-att_sheet.date_from).days + 1
                att_sheet.no_of_total_days = no_of_total_days

            if att_sheet.att_policy_id.work_day_without_week_ph:
                # no_of_day_list = att_sheet.line_ids.filtered(lambda l: l.status not in ("weekend", "ph")).mapped('date')
                # no_of_days = len(set(no_of_day_list))

                # line_days = len(set(att_sheet.line_ids.mapped('date')))
                # join_resign = no_of_total_days-line_days
                wk_ph_list = att_sheet.line_ids.filtered(lambda l: l.status in ("weekend", "ph")).mapped('date')
                wk_ph_days = len(set(wk_ph_list))
                no_of_days = no_of_total_days-wk_ph_days
            else:
                #no_of_day_list = att_sheet.line_ids.mapped('date')
                no_of_days = no_of_total_days

            att_sheet.no_of_days = no_of_days

            try:
                att_sheet.per_day_salary = att_sheet.gross_salary / no_of_days
            except:
                att_sheet.per_day_salary = 0

            # try:
            #     att_sheet.per_day_salary_max = att_sheet.gross_salary / att_sheet.no_of_total_days
            # except:
            #     att_sheet.per_day_salary_max = 0

            if policy_id.ot_calc_type == 'fixed':
                self.ot_day_count = emp.contract_id.ot_day_count
                self.ot_daily_salary = emp.contract_id.ot_daily_salary
            else:
                self.ot_day_count = self.no_of_days
                try:
                    self.ot_daily_salary = self.gross_salary / self.no_of_days
                except:
                    self.ot_daily_salary = 0

    # get attendance sheet from attendance details
    def get_attendances(self):
        for att_sheet in self:
            att_sheet.line_ids.unlink()
            att_line = self.env["attendance.sheet.line"]
            from_date = att_sheet.date_from
            to_date = att_sheet.date_to
            emp = att_sheet.employee_id
            tz = pytz.timezone(emp.tz)
            if not tz:
                raise exceptions.Warning(
                    "Please add time zone for employee : %s" % emp.name)
            calendar_id = emp.contract_id.resource_calendar_id
            if not calendar_id:
                raise ValidationError(_(
                    'Please add working hours to the %s `s contract ' % emp.name))
            policy_id = att_sheet.att_policy_id
            if not policy_id:
                raise ValidationError(_(
                    'Please add Attendance Policy to the %s `s contract ' % emp.name))

            att_obj = self.env['employee.attendance.sheet.line'].search(
                [('date', '>=', from_date), ('date', '<=', to_date), ('employee_id', '=', emp.id)], order='date ASC')

            for rec in att_obj:
                if rec.note:
                    note = rec.note
                else:
                    note = rec.manual_reason

                punch_count = rec.punch_count

                if rec.status == 'leave':
                    leave_id_obj = self.env['hr.leave.details'].search([('employee_id', '=', rec.employee_id.id),
                                                                    ('leave_date', '=', rec.date)], limit=1)
                    note = leave_id_obj.leave_id.holiday_status_id.type_code or leave_id_obj.leave_id.holiday_status_id.name
                vals = {
                    'att_sheet_id': att_sheet.id,
                    'employee_id': rec.employee_id,
                    'date': rec.date,
                    'day': rec.day,
                    'pl_sign_in': rec.pl_sign_in,
                    'pl_sign_out': rec.pl_sign_out,
                    'ac_sign_in': rec.ac_sign_in,
                    'ac_sign_out': rec.ac_sign_out,
                    'worked_hours': rec.worked_hours,
                    'act_late_in': rec.act_late_in,
                    'late_in': rec.late_in,
                    'act_overtime':  0.00 if rec.overtime > 0 and rec.ovt_flag == '0' else rec.act_overtime,
                    'overtime':  0.00 if rec.overtime > 0 and rec.ovt_flag == '0' else rec.overtime,
                    'act_diff_time': rec.act_diff_time,
                    'diff_time': rec.diff_time,
                    'status': rec.status,
                    'note': '' if rec.overtime > 0 and rec.ovt_flag == '0' else note,
                    'punch_count': punch_count
                }
                att_line.create(vals)

            #-----------
            no_of_total_days = 0
            if att_sheet.date_from and att_sheet.date_to:
                no_of_total_days = (att_sheet.date_to - att_sheet.date_from).days + 1
                att_sheet.no_of_total_days = no_of_total_days

            if att_sheet.att_policy_id.work_day_without_week_ph:
                # no_of_day_list = att_sheet.line_ids.filtered(lambda l: l.status not in ("weekend", "ph")).mapped('date')
                # no_of_days = len(set(no_of_day_list))

                # line_days = len(set(att_sheet.line_ids.mapped('date')))
                # join_resign = no_of_total_days-line_days
                wk_ph_list = att_sheet.line_ids.filtered(lambda l: l.status in ("weekend", "ph")).mapped('date')
                wk_ph_days = len(set(wk_ph_list))
                no_of_days = no_of_total_days - wk_ph_days
            else:
                #no_of_day_list = att_sheet.line_ids.mapped('date')
                no_of_days = no_of_total_days

            att_sheet.no_of_days = no_of_days
            try:
                att_sheet.per_day_salary = att_sheet.gross_salary / no_of_days
            except:
                att_sheet.per_day_salary = 0

            # try:
            #     att_sheet.per_day_salary_max = att_sheet.gross_salary / att_sheet.no_of_total_days
            # except:
            #     att_sheet.per_day_salary_max = 0

            if policy_id.ot_calc_type == 'fixed':
                self.ot_day_count = emp.contract_id.ot_day_count
                self.ot_daily_salary = emp.contract_id.ot_daily_salary
            else:
                self.ot_day_count = self.no_of_days
                try:
                    self.ot_daily_salary = self.gross_salary / self.no_of_days
                except:
                    self.ot_daily_salary = 0

            ndays=0
            if self.date_to:
                ndays = monthrange(self.date_to.year, self.date_to.month)[1]
            self.no_of_calendar_days = ndays

            if self.date_from and self.date_to:
                self.no_of_total_days = (self.date_to-self.date_from).days + 1


            extra_allowance = self.env['employee.attendance.sheet.line'].sudo().search(
                [('date', '>=', from_date), ('date', '<=', to_date), ('employee_id', '=', emp.id),('ovt_flag', '=', '3')])
            self.no_extra_allowance = (len(extra_allowance))

    def action_payslip(self):
        self.ensure_one()
        # payslip_id = self.payslip_id
        # if not payslip_id:
        #     payslip_id = self.create_payslip()[0]
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.payslip',
            'view_mode': 'form',
            'view_type': 'form',
            'res_id': self.payslip_id.id,
            'views': [(False, 'form')],
        }

    def action_create_payslip(self):
        payslip_obj = self.env['hr.payslip']
        for sheet in self:
            if sheet.payslip_id:
                raise ValidationError(_('Payslip Has Been Created Before for %s') % sheet.employee_id.name)
            new_payslip = payslip_obj.new({
                'employee_id': sheet.employee_id.id,
                'date_from': sheet.date_from,
                'date_to': sheet.date_to,
            })
            new_payslip._onchange_employee()
            payslip_dict = new_payslip._convert_to_write({
                name: new_payslip[name] for name in new_payslip._cache})
            payslip_id = payslip_obj.create(payslip_dict)
            worked_day_lines = self._get_workday_lines()
            payslip_id.worked_days_line_ids = [(0, 0, x) for x in
                                               worked_day_lines]

            # -------- call output lines
            # payslip_id.get_other_inputs()
            # ---------

            payslip_id.compute_sheet()
            sheet.payslip_id = payslip_id

    def _get_workday_lines(self):
        self.ensure_one()
        contract = self.contract_id
        work_entry_obj = self.env['hr.work.entry.type']
        work_entry_types = self.contract_id.structure_type_id.default_struct_id.unpaid_work_entry_type_ids
        if not work_entry_types:
            raise ValidationError(_(
                "Please Add Unpaid Work Entry To %s Salary Structure" % self.contract_id.name))

        work_entry_type = work_entry_types[0]

        daily_alw_work_entry = work_entry_obj.search([('code', '=', 'ATTSHDLA')])
        overtime_alw_work_entry = work_entry_obj.search([('code', '=', 'ATTSHOTA')])
        overtime_work_entry = work_entry_obj.search([('code', '=', 'ATTSHOT')])
        att_bonus_work_entry = work_entry_obj.search([('code', '=', 'ATTSHBONUS')])
        latein_work_entry = work_entry_obj.search([('code', '=', 'ATTSHLI')])
        absence_work_entry = work_entry_obj.search([('code', '=', 'ATTSHAB')])
        difftime_work_entry = work_entry_obj.search([('code', '=', 'ATTSHDT')])
        lwp_work_entry = work_entry_obj.search([('code', '=', 'ATTSHLWP')])
        tiff_work_entry = work_entry_obj.search([('code', '=', 'ATTSHTIFFIN')])
        ml_work_entry = work_entry_obj.search([('code', '=', 'ATTSHML')])
        extra_alw_work_entry = work_entry_obj.search([('code', '=', 'ATTSHEA')])
        jrd_work_entry = work_entry_obj.search([('code', '=', 'ATTSJRD')])

        if not daily_alw_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Daily Allowance With Code ATTSHDLA'))
        if not overtime_alw_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Overtime Allowance With Code ATTSHOTA'))
        if not overtime_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Attendance Sheet Overtime With Code ATTSHOT'))
        if not att_bonus_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Attendance Bonus With Code ATTSHBONUS'))
        if not latein_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Attendance Sheet Late In With Code ATTSHLI'))
        if not absence_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Attendance Sheet Absence With Code ATTSHAB'))
        if not difftime_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Attendance Sheet Diff Time With Code ATTSHDT'))
        if not lwp_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For LWP Leave With Code ATTSHLWP'))
        if not tiff_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Tiffin Allowance With Code ATTSHTIFFIN'))
        if not ml_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Medical leave Deduction With Code ATTSHML'))
        if not extra_alw_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Extra Allowance With Code ATTSHEA'))
        if not jrd_work_entry:
            raise ValidationError(_(
                'Please Add Work Entry Type For Attendance Sheet Join/Resign With Code ATTSJRD'))

        daily_allowance = [{
            'name': "Daily Allowance",
            'code': 'ATTSHDLA',
            'work_entry_type_id': daily_alw_work_entry[0].id,
            'sequence': 27,
            'number_of_days': self.no_presence,
            'amount': self.contract_id.daily_allowance * self.no_presence
        }]

        ot_allowances = [{
            'name': "Overtime Allowance",
            'code': 'ATTSHOTA',
            'work_entry_type_id': overtime_alw_work_entry[0].id,
            'sequence': 25,
            'number_of_days': self.no_overtime,
            'number_of_hours': self.tot_overtime,
            'amount': self.ot_daily_allowance * self.no_overtime
        }]
        if contract.ot_type == 'daily':
            overtime_amt = self.ot_daily_salary * self.no_overtime
        else:
            ot_mint = ((timedelta(hours=math.modf(self.tot_overtime)[0]) + timedelta(seconds=30)).seconds // 60) % 60
            overtime_amt = (contract.ot_hourly_rate * int(self.tot_overtime)) + (
                        contract.ot_hourly_rate * (ot_mint / 60))
        att_bonus = [{
            'name': "Attendance Bonus",
            'code': 'ATTBONUS',
            'work_entry_type_id': att_bonus_work_entry[0].id,
            'sequence': 25,
            'number_of_days': self.no_att_bonus,
            'number_of_hours': self.tot_presence,
            'amount': contract.att_bonus_rate * self.no_att_bonus
        }]
        overtime = [{
            'name': "Overtime",
            'code': 'ATTSHOT',
            'work_entry_type_id': overtime_work_entry[0].id,
            'sequence': 30,
            'number_of_days': self.no_overtime,
            'number_of_hours': self.tot_overtime,
            'amount': overtime_amt
        }]
        absence = [{
            'name': "Absence",
            'code': 'ATTSHAB',
            'work_entry_type_id': absence_work_entry[0].id,
            'sequence': 35,
            'number_of_days': self.no_absence,
            'number_of_hours': self.tot_absence,
            'amount': self.per_day_salary * self.no_absence
        }]
        join_resign_ded = [{
            'name': "Join/Resign Deduction",
            'code': 'ATTSJRD',
            'work_entry_type_id': jrd_work_entry[0].id,
            'sequence': 36,
            'number_of_days': self.no_join_resign_ded_count,
            'amount': self.per_day_salary * self.no_join_resign_ded_count
        }]

        leave_lwp = [{
            'name': "LWP",
            'code': 'ATTSHLWP',
            'work_entry_type_id': lwp_work_entry[0].id,
            'sequence': 37,
            'number_of_days': self.no_lwp,
            'amount': self.per_day_salary * self.no_lwp
        }]
        late = [{
            'name': "Late In",
            'code': 'ATTSHLI',
            'work_entry_type_id': latein_work_entry[0].id,
            'sequence': 40,
            'number_of_days': self.actual_late_count,
            'number_of_hours': self.tot_late,
            'amount': self.per_day_salary * self.actual_late_count
        }]
        difftime = [{
            'name': "Difference time",
            'code': 'ATTSHDT',
            'work_entry_type_id': difftime_work_entry[0].id,
            'sequence': 45,
            'number_of_days': self.actual_diff_count,
            'number_of_hours': self.tot_difftime,
            'amount': self.per_day_salary * self.actual_diff_count
        }]
        extra_alw = [{
            'name': "Extra Allowance",
            'code': 'ATTSHEA',
            'work_entry_type_id': extra_alw_work_entry[0].id,
            'sequence': 46,
            'number_of_days': self.no_extra_allowance,
            'amount': self.no_extra_allowance * (self.gross_salary/ self.no_of_calendar_days)
        }]
        ml_deduction = [{
            'name': "Medical Leave Deduction",
            'code': 'ATTSHML',
            'work_entry_type_id': ml_work_entry[0].id,
            'sequence': 50,
            'number_of_days': self.no_ml,
            'amount': (self.basic_salary/self.no_of_calendar_days) * (self.no_ml/2)
        }]

        per_day_tiffin=0
        if self.contract_id.is_tiffin_alw_allowed:
            if self.contract_id.tiffin_alw_type=="0":
                per_day_tiffin = self.contract_id.tiffin_allowance
            elif self.contract_id.tiffin_alw_type=="1":
                try:
                    per_day_tiffin = round(self.contract_id.tiffin_allowance/self.no_of_days, 2)
                except:
                    per_day_tiffin = 0

        tiffin = [{
            'name': "Tiffin Allowance",
            'code': 'ATTSHTIFFIN',
            'work_entry_type_id': tiff_work_entry[0].id,
            'sequence': 46,
            'number_of_days': self.no_presence,
            'number_of_hours': self.tot_presence,
            'amount': per_day_tiffin * self.no_presence
        }]
        worked_days_lines = att_bonus + daily_allowance + ot_allowances + overtime + extra_alw + late + absence + join_resign_ded + difftime + leave_lwp + tiffin + ml_deduction
        return worked_days_lines

    # def create_payslip(self):
    #     payslips = self.env['hr.payslip']
    #     for att_sheet in self:
    #         if att_sheet.payslip_id:
    #             continue
    #         from_date = att_sheet.date_from
    #         to_date = att_sheet.date_to
    #         employee = att_sheet.employee_id
    #         slip_data = self.env['hr.payslip'].onchange_employee_id(from_date,
    #                                                                 to_date,
    #                                                                 employee.id,
    #                                                                 contract_id=False)
    #         contract_id = slip_data['value'].get('contract_id')
    #         if not contract_id:
    #             raise exceptions.Warning(
    #                 'There is No Contracts for %s That covers the period of the Attendance sheet' % employee.name)
    #         worked_days_line_ids = slip_data['value'].get(
    #             'worked_days_line_ids')
    #
    #         overtime = [{
    #             'name': "Overtime",
    #             'code': 'OVT',
    #             'contract_id': contract_id,
    #             'sequence': 30,
    #             'number_of_days': att_sheet.no_overtime,
    #             'number_of_hours': att_sheet.tot_overtime,
    #         }]
    #         absence = [{
    #             'name': "Absence",
    #             'code': 'ABS',
    #             'contract_id': contract_id,
    #             'sequence': 35,
    #             'number_of_days': att_sheet.no_absence,
    #             'number_of_hours': att_sheet.tot_absence,
    #         }]
    #         late = [{
    #             'name': "Late In",
    #             'code': 'LATE',
    #             'contract_id': contract_id,
    #             'sequence': 40,
    #             'number_of_days': att_sheet.no_late,
    #             'number_of_hours': att_sheet.tot_late,
    #         }]
    #         difftime = [{
    #             'name': "Difference time",
    #             'code': 'DIFFT',
    #             'contract_id': contract_id,
    #             'sequence': 45,
    #             'number_of_days': att_sheet.no_difftime,
    #             'number_of_hours': att_sheet.tot_difftime,
    #         }]
    #         worked_days_line_ids += overtime + late + absence + difftime
    #
    #         res = {
    #             'employee_id': employee.id,
    #             'name': slip_data['value'].get('name'),
    #             'struct_id': slip_data['value'].get('struct_id'),
    #             'contract_id': contract_id,
    #             'input_line_ids': [(0, 0, x) for x in
    #                                slip_data['value'].get('input_line_ids')],
    #             'worked_days_line_ids': [(0, 0, x) for x in
    #                                      worked_days_line_ids],
    #             'date_from': from_date,
    #             'date_to': to_date,
    #         }
    #         new_payslip = self.env['hr.payslip'].create(res)
    #         att_sheet.payslip_id = new_payslip
    #         payslips += new_payslip
    #     return payslips


class AttendanceSheetLine(models.Model):
    _name = 'attendance.sheet.line'
    _description = 'attendance.sheet.line'

    state = fields.Selection([
        ('draft', 'Draft'),
        ('sum', 'Summary'),
        ('confirm', 'Confirmed'),
        ('done', 'Approved')], related='att_sheet_id.state', store=True, )

    date = fields.Date("Date")
    day = fields.Selection([
        ('0', 'Monday'),
        ('1', 'Tuesday'),
        ('2', 'Wednesday'),
        ('3', 'Thursday'),
        ('4', 'Friday'),
        ('5', 'Saturday'),
        ('6', 'Sunday')
    ], 'Day of Week', required=True, index=True, )
    att_sheet_id = fields.Many2one(comodel_name='attendance.sheet',
                                   ondelete="cascade",
                                   string='Attendance Sheet', readonly=True)
    employee_id = fields.Many2one(related='att_sheet_id.employee_id',
                                  string='Employee')
    pl_sign_in = fields.Float("Planned sign in", readonly=True)
    pl_sign_out = fields.Float("Planned sign out", readonly=True)
    worked_hours = fields.Float("Worked Hours", readonly=True)
    ac_sign_in = fields.Float("Actual sign in", readonly=True)
    ac_sign_out = fields.Float("Actual sign out", readonly=True)
    overtime = fields.Float("Overtime", readonly=True)
    act_overtime = fields.Float("Actual Overtime", readonly=True)
    late_in = fields.Float("Late In", readonly=True)
    diff_time = fields.Float("Diff Time",
                             help="Diffrence between the working time and attendance time(s) ",
                             readonly=True)
    act_late_in = fields.Float("Actual Late In", readonly=True)
    act_diff_time = fields.Float("Actual Diff Time",
                                 help="Diffrence between the working time and attendance time(s) ",
                                 readonly=True)
    status = fields.Selection(string="Status",
                              selection=[('ab', 'Absence'),
                                         ('weekend', 'Week End'),
                                         ('ph', 'Public Holiday'),
                                         ('leave', 'Leave'), ],
                              required=False, readonly=True)
    note = fields.Text("Note", readonly=True)
    punch_count = fields.Integer(string='Punch Count', default=1)
