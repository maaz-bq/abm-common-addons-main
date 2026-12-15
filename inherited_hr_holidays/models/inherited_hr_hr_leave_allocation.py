from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError


class HolidaysAllocation(models.Model):
    """ Inherited leave allocation"""
    _inherit = 'hr.leave.allocation'

    company_id = fields.Many2one('res.company', related="employee_id.company_id", string="Company", store=True)

    holiday_status_id = fields.Many2one(
        "hr.leave.type", string="Time Off Type", required=True, readonly=True,
        states={'draft': [('readonly', False)], 'confirm': [('readonly', False)]})
    # validity_start = fields.Date("Validity From")
    # validity_stop = fields.Date("Validity To")

    # @api.onchange('holiday_status_id')
    # def _holiday_status_id(self):
    #     if self.employee_id:
    #         if self.holiday_status_id.is_allow_probation == False:
    #             if self.employee_id.employee_type_id.is_probation:
    #                 raise UserError(
    #                     _("Warning! Probation Employee is not Allowed For This Time Off. ")
    #                 )
    @api.onchange('holiday_status_id')
    def _holiday_status_id(self):
        if self.employee_id and self.holiday_status_id:
            if self.holiday_status_id.is_allow_probation == False:
                if self.employee_id.employee_type_id.is_probation == True:
                    raise UserError(
                        _("Warning! This Employee is not Allowed For This Time Off. ")
                    )
            # self.validity_start = self.env['hr.leave.type'].search(
            #     [('name', '=', self.holiday_status_id)])
        # for rec in self:
        #     rec.validity_start = self.holiday_status_id.validity_start
        #     rec.validity_stop = self.holiday_status_id.validity_stop


#     def _check_probationary_validity(self, employee_id):
#         # probation period not checking now
#         employee = employee_id
#         joining_date = employee.initial_employment_date
#         today = fields.Date.today()
#         probationary_period = employee.probation_period.length
# 
#         date_diff = relativedelta(fields.Date.from_string(today), fields.Date.from_string(joining_date))
#         month_diff = (date_diff.years * 12) + (date_diff.months) + (date_diff.days * 0.032854)
#         if month_diff < probationary_period:
#             number_of_days = 0.0
#             return number_of_days
#         else:
#             pass

#     def _prepare_holiday_values(self, employee):
#         self.ensure_one()
#         number_of_days = self._check_probationary_validity(employee)
#         values = {
#             'name': self.name,
#             'holiday_type': 'employee',
#             'holiday_status_id': self.holiday_status_id.id,
#             'notes': self.notes,
#             'number_of_days': number_of_days if number_of_days == 0.00 else self.number_of_days,
#             'parent_id': self.id,
#             'employee_id': employee.id,
#             'allocation_type': self.allocation_type,
#             'date_to': self.date_to,
#             'interval_unit': self.interval_unit,
#             'interval_number': self.interval_number,
#             'number_per_interval': self.number_per_interval,
#             'unit_per_interval': self.unit_per_interval,
#         }
#         return values
