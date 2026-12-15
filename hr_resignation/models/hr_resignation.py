# -*- coding: utf-8 -*-
import datetime
from datetime import datetime, timedelta
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


date_format = "%Y-%m-%d"
RESIGNATION_TYPE = [('resigned', 'Normal Resignation'),
                    ('fired', 'Fired by the company')]


class HrResignation(models.Model):
    _name = 'hr.resignation'
    _description = 'hr.resignation'
    _inherit = 'mail.thread'
    _rec_name = 'employee_id'

    name = fields.Char(string='Separation Reference', copy=False, readonly=True, index=True,
                       default=lambda self: _('New'))
    employee_id = fields.Many2one('hr.employee', string="Employee", default=lambda self: self.env.user.employee_id.id,
                                  help='Name of the employee for whom the request is creating')
    id_card_no = fields.Char(string="Employee ID", size=20)
    department_id = fields.Many2one('hr.department', string="Department", related='employee_id.department_id',
                                    help='Department of the employee')
    job_id = fields.Many2one('hr.job', string="Designation")
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location')
    resign_confirm_date = fields.Date(string="Confirmed Date",
                                      help='Date on which the request is confirmed by the employee.',
                                      track_visibility="always")
    approved_revealing_date = fields.Date(string="Approved Last Day Of Employee",
                                          help='Date on which the request is confirmed by the manager.',
                                          track_visibility="always")
    joined_date = fields.Date(string="Date of Joining", required=False, readonly=True,
                              related="employee_id.initial_employment_date",
                              help='Joining date of the employee.i.e Start date of the first contract')

    expected_revealing_date = fields.Date(string="Last Working Day",
                                          help='Employee requested date on which he is revealing from the company.')
    reason = fields.Text(string="Reason", help='Specify reason for leaving the company')
    notice_period = fields.Integer(string="Notice Period")
    state = fields.Selection(
        [('draft', 'Draft'), ('confirm', 'Confirm'), ('approved', 'Approved'), ('cancel', 'Cancelled')],
        string='Status', default='draft', track_visibility="always")
    resignation_type = fields.Selection(selection=RESIGNATION_TYPE, help="Select the type of resignation: normal "
                                                                         "resignation or fired by the company")
    resignation_type_id = fields.Many2one('hr.separation.type.settings', string='Resignation Type')
    read_only = fields.Boolean(string="check field")
    employee_contract = fields.Char(String="Contract")
    submit_date = fields.Date(string='Submission Date', default=fields.Date.context_today)
    deduction = fields.Integer(string="Deduction (%)")
    gross_salary = fields.Float(string="Gross Salary")
    deduction_of_gross = fields.Float(string="Deduction of Gross Salary")
    attachment_ids = fields.Many2many('ir.attachment', 'separation_attachment_id', string="Document Attachment", help="Attach files here")

    @api.onchange('days', 'submit_date', 'expected_revealing_date')
    @api.depends('days')
    def _get_number_of_days(self):
        if self.submit_date and self.expected_revealing_date:
            start_date = self.submit_date
            end_date = self.expected_revealing_date
            d1 = datetime.strptime(str(start_date), "%Y-%m-%d")
            d2 = datetime.strptime(str(end_date), "%Y-%m-%d")
            date_difference = d2 - d1
            self.notice_period = date_difference.days

        for rec in self:
            if rec.notice_period:
                no_of_notice_period = self.env['hr.resignation.notice.period.setting'].search([('days', '=', self.notice_period)])
                for notice in no_of_notice_period:
                    self.deduction = notice.particular

    @api.onchange('employee_id', 'expected_revealing_date')
    def _onchange_gross_salary(self):
        if self.employee_id and self.gross_salary:
            for rec in self:
                rec.deduction_of_gross = (rec.gross_salary * rec.deduction) / 100

    @api.onchange('employee_id')
    @api.depends('employee_id')
    def _compute_read_only(self):
        """ Use this function to check weather the user has the permission to change the employee"""
        res_user = self.env['res.users'].search([('id', '=', self._uid)])
        if res_user.has_group('hr.group_hr_user'):
            self.read_only = True
        else:
            self.read_only = False

    # @api.onchange('employee_id')
    # def set_join_date(self):
    #     self.joined_date = self.employee_id.joining_date if self.employee_id.joining_date else ''

    @api.onchange('employee_id')
    def onchange_employee_id(self):
        if self.employee_id:
            self.work_location_id = self.employee_id.work_location_id.id
            self.department_id = self.employee_id and self.employee_id.department_id and \
                                 self.employee_id.department_id.id or False,
            self.id_card_no = self.employee_id.id_card_no
            self.job_id = self.employee_id.job_id.id
            self.joined_date = self.employee_id.initial_employment_date

    @api.model
    def create(self, vals):
        # assigning the sequence for the record
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('hr.resignation') or _('New')
        res = super(HrResignation, self).create(vals)
        return res

    @api.constrains('employee_id')
    def check_employee(self):
        # Checking whether the user is creating leave request of his/her own
        for rec in self:
            if not self.env.user.has_group('hr.group_hr_user'):
                if rec.employee_id.user_id.id and rec.employee_id.user_id.id != self.env.uid:
                    raise ValidationError(_('You cannot create request for other employees'))

    @api.onchange('employee_id')
    @api.depends('employee_id')
    def check_request_existence(self):
        # Check whether any resignation request already exists
        for rec in self:
            if rec.employee_id:
                resignation_request = self.env['hr.resignation'].search([('employee_id', '=', rec.employee_id.id),
                                                                         ('state', 'in', ['confirm', 'approved'])])
                if resignation_request:
                    raise ValidationError(_('There is a resignation request in confirmed or'
                                            ' approved state for this employee'))
                if rec.employee_id:
                    no_of_contract = self.env['hr.contract'].search([('employee_id', '=', self.employee_id.id)])
                    for contracts in no_of_contract:
                        if contracts.state == 'open':
                            rec.employee_contract = contracts.name
                            rec.gross_salary = contracts.gross_salary
                            rec.notice_period = contracts.notice_days

    @api.constrains('joined_date')
    def _check_dates(self):
        # validating the entered dates
        for rec in self:
            resignation_request = self.env['hr.resignation'].search([('employee_id', '=', rec.employee_id.id),
                                                                     ('state', 'in', ['confirm', 'approved'])])
            if resignation_request:
                raise ValidationError(_('There is a resignation request in confirmed or'
                                        ' approved state for this employee'))

    def confirm_resignation(self):
        if self.joined_date:
            if self.joined_date >= self.expected_revealing_date:
                raise ValidationError(_('Last date of the Employee must be anterior to Joining date'))
            for rec in self:
                rec.state = 'confirm'
                rec.resign_confirm_date = str(datetime.now())
        else:
            raise ValidationError(_('Please set joining date for employee'))

    def cancel_resignation(self):
        for rec in self:
            rec.state = 'cancel'

    def reject_resignation(self):
        for records in self:
            if self.state == 'approved':
                if self.employee_id.pf_settlement_status:
                    raise UserError('You cannot cancel this record. At first cancel pf final settlement record of this employee')
                else:
                    records.employee_id.resigned = False
                    records.employee_id.resign_date = None

                    records.employee_id.is_separated = False
                    records.employee_id.separation_date = None

                    records.sudo().write({'state': 'cancel'})
            else:
                records.sudo().write({'state': 'cancel'})

    def reset_to_draft(self):
        for rec in self:
            rec.state = 'draft'
            rec.employee_id.active = True
            rec.employee_id.resigned = False
            rec.employee_id.fired = False
            rec.employee_id.resign_date = None

            rec.employee_id.is_separated = False
            rec.employee_id.separation_date = None


    def approve_resignation(self):
        for rec in self:
            if rec.expected_revealing_date and rec.resign_confirm_date:
                no_of_contract = self.env['hr.contract'].search([('employee_id', '=', self.employee_id.id),('state', '=', 'open')], limit = 1)
                for cont in no_of_contract:
                    if cont.state == 'open':
                        rec.employee_contract = cont.name
                        rec.approved_revealing_date = rec.resign_confirm_date + timedelta(days=cont.notice_days)
                    else:
                        rec.approved_revealing_date = rec.expected_revealing_date

                # Changing state of the employee if resigning today
                #if rec.expected_revealing_date <= fields.Date.today() and rec.employee_id.active:
                    #rec.employee_id.active = True
                    # Changing fields in the employee table with respect to resignation

                if rec.resignation_type_id:
                    rec.state = 'approved'
                    rec.employee_id.is_separated = True
                    rec.employee_id.separation_date = rec.expected_revealing_date

                    rec.employee_id.resign_date = rec.expected_revealing_date
                    if rec.resignation_type_id.type == 'resigned':
                        rec.employee_id.resigned = True
                    elif rec.resignation_type_id.type == 'fired':
                        rec.employee_id.fired = True
                else:
                    raise UserError(_('Please enter separation type!'))

                    # if rec.resignation_type == 'resigned':
                    #     rec.employee_id.resigned = True
                    # else:
                    #     rec.employee_id.fired = True
                    # # Removing and deactivating user
                    # if rec.employee_id.user_id:
                    #     rec.employee_id.user_id.active = False
                    #     rec.employee_id.user_id = None
            else:
                raise ValidationError(_('Please enter valid dates.'))

    def update_employee_status(self):
        resignation = self.env['hr.resignation'].search([('state', '=', 'approved')])
        for rec in resignation:
            if rec.expected_revealing_date <= fields.Date.today() and rec.employee_id.active:
                rec.employee_id.active = True
                # Changing fields in the employee table with respect to resignation
                rec.employee_id.resign_date = rec.expected_revealing_date
                # if rec.resignation_type == 'resigned':
                #     rec.employee_id.resigned = True
                # else:
                #     rec.employee_id.fired = True
                # # Removing and deactivating user
                # if rec.employee_id.user_id:
                #     rec.employee_id.user_id.active = False
                #     rec.employee_id.user_id = None


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    resign_date = fields.Date('Resign Date', readonly=True, help="Date of the resignation")
    resigned = fields.Boolean(string="Resigned", default=False, store=True,
                              help="If checked then employee has resigned")
    fired = fields.Boolean(string="Fired", default=False, store=True, help="If checked then employee has fired")
