from odoo import models, fields, api
from pytz import timezone, UTC
from odoo.addons.resource.models.resource import float_to_time, HOURS_PER_DAY
from datetime import datetime, time

class HrLeave(models.Model):
    _inherit = 'hr.leave'

    id_card_no = fields.Char(string="Employee ID", size=20, related='employee_id.id_card_no')
    device_user_id = fields.Char(string='Biometric Device ID', size=8, related='employee_id.device_user_id')

    def _get_number_of_days_include_weekends(self, date_from, date_to, employee_id):
        """ Returns a float equals to the timedelta between two dates given as string."""
        if employee_id:
            if self.request_unit_half or self.request_unit_hours:
                return 0
            else:
                return abs((date_from - date_to).days)

    @api.onchange('date_from', 'date_to', 'employee_id', 'holiday_status_id.exclude_weekends')
    def _onchange_leave_dates(self):
        if self.date_from and self.date_to:
            if not self.holiday_status_id.exclude_weekends:
                self.number_of_days = self._get_number_of_days_include_weekends(self.date_from, self.date_to, self.employee_id.id)
            else:
                self.number_of_days = self._get_number_of_days(self.date_from, self.date_to, self.employee_id.id)['days']
        else:
            self.number_of_days = 0

    # @api.onchange('holiday_status_id')
    # def recompute_no_days(self):
    #     if self.holiday_status_id:
    #         self._onchange_leave_dates()
    #
    # def _get_number_of_days(self, date_from, date_to, employee_id):
    #     context_data = {'employee_id': employee_id,
    #                     'from_leave_request': True,
    #                     'exclude_weekends': False}
    #
    #     if (self.holiday_status_id.exclude_weekends or
    #             not self.holiday_status_id):
    #         context_data['exclude_weekends'] = True
    #
    #     instance = self.with_context(context_data)
    #     return super(HrLeave, instance)._get_number_of_days(
    #         date_from,
    #         date_to,
    #         employee_id,
    #     )
    
    @api.depends('number_of_days')
    def _compute_number_of_hours_display(self):
        for holiday in self:
            #----------- for weekend exclude or not
            context_data = {'from_leave_request': True,
                        'exclude_weekends' : False}        
            if (holiday.holiday_status_id.exclude_weekends or
                    not holiday.holiday_status_id):
                context_data['exclude_weekends'] = True                
            #instance = self.with_context(context_data)
            #---------------------------------------------------
            
            calendar = holiday._get_calendar()
            if holiday.date_from and holiday.date_to:
                # Take attendances into account, in case the leave validated
                # Otherwise, this will result into number_of_hours = 0
                # and number_of_hours_display = 0 or (#day * calendar.hours_per_day),
                # which could be wrong if the employee doesn't work the same number
                # hours each day
                if holiday.state == 'validate':                    
                    start_dt = holiday.date_from
                    end_dt = holiday.date_to
                    if not start_dt.tzinfo:
                        start_dt = start_dt.replace(tzinfo=UTC)
                    if not end_dt.tzinfo:
                        end_dt = end_dt.replace(tzinfo=UTC)
                    
                    intervals = calendar.with_context(context_data)._attendance_intervals(start_dt, end_dt, holiday.employee_id.resource_id) \
                                - calendar._leave_intervals(start_dt, end_dt, None)  # Substract Global Leaves
                    
                    number_of_hours = sum((stop - start).total_seconds() / 3600 for start, stop, dummy in intervals)
                else:
                    number_of_hours = holiday._get_number_of_days(holiday.date_from, holiday.date_to, holiday.employee_id.id)['hours']
                holiday.number_of_hours_display = number_of_hours or (holiday.number_of_days * (calendar.hours_per_day or HOURS_PER_DAY))
            else:
                holiday.number_of_hours_display = 0
