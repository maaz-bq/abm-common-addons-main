from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta


class EmployeeContractUpdate(models.Model):
    _name = 'hr.contract.update'
    _description = "Employee Contract Update"
    _order = "id desc"

    name = fields.Char(string='Name', copy=False, tracking=True)
    type = fields.Selection(
        [('increment', 'Increment'), ('decrement', 'Decrement')],
        string='Type', default='increment', track_visibility="always")
    confirm_date = fields.Date(string="Confirmed Date", track_visibility="always")
    effective_date = fields.Date(string="Effective Date")
    state = fields.Selection(
        [('draft', 'Draft'), ('confirm', 'Confirm'), ('approved', 'Approved'), ('cancel', 'Rejected')],
        string='Status', default='draft', track_visibility="always")
    hr_contract_update_line_ids = fields.One2many('hr.contract.update.line', 'hr_contract_update_id')
    total_gross_salary = fields.Float(string='Total Gross Salary', compute='_compute_total_amt')
    total_amount = fields.Float(string='Total Amount', compute='_compute_total_amt')
    total_new_gross_salary = fields.Float(string='Total New Gross Salary', compute='_compute_total_amt')
    next_increment_date = fields.Date(string='Next Increment Date')
    yearly_increment = fields.Boolean(string='Yearly Increment', default=False)

    _sql_constraints = [
        ('unique_employee_name', 'unique (name)', 'Name should not be same!')]

    def confirmation_date(self):
        for rec in self:
            rec.state = 'confirm'
            rec.confirm_date = str(datetime.now())

    def reset_to_draft(self):
        for rec in self:
            rec.state = 'draft'

    def approve_contract_update(self):
        for rec in self.hr_contract_update_line_ids:
            rec.employee_id.contract_id.state = 'cancel'
            new_contract = rec.employee_id.contract_id.copy()
            new_contract.date_start = self.effective_date
            new_contract.gross_salary = rec.new_gross_salary
            basic_value = 0
            hra_value = 0
            da_value = 0
            travel_value = 0
            meal_value = 0
            medical_value = 0
            pf_value = 0
            company_pf_value = 0
            festival_bonus_value = 0

            basic_row = self.env['hr.contract.particular.settings'].search([])
            for rec2 in basic_row:
                if rec2.name == 'basic' and (rec2.value > 0 and rec2.value <= 100):
                    basic_value = rec2.value
                elif rec2.name == 'hra' and (rec2.value > 0 and rec2.value <= 100):
                    hra_value = rec2.value
                elif rec2.name == 'da' and (rec2.value > 0 and rec2.value <= 100):
                    da_value = rec2.value
                elif rec2.name == 'travel' and (rec2.value > 0 and rec2.value <= 100):
                    travel_value = rec2.value
                elif rec2.name == 'meal' and (rec2.value > 0 and rec2.value <= 100):
                    meal_value = rec2.value
                elif rec2.name == 'medical' and (rec2.value > 0 and rec2.value <= 100):
                    medical_value = rec2.value
                elif rec2.name == 'pf' and (rec2.value > 0 and rec2.value <= 100):
                    pf_value = rec2.value
                elif rec2.name == 'company_pf' and (rec2.value > 0 and rec2.value <= 100):
                    company_pf_value = rec2.value
                elif rec2.name == 'festival_bonus' and (rec2.value > 0 and rec2.value <= 100):
                    festival_bonus_value = rec2.value

            if basic_value:
                new_contract.wage = round(new_contract.gross_salary * (basic_value / 100))
            if hra_value:
                new_contract.hra = round(new_contract.gross_salary * (hra_value / 100))
            if da_value:
                new_contract.da = round(new_contract.gross_salary * (da_value / 100))
            if travel_value:
                new_contract.travel_allowance = round(new_contract.gross_salary * (travel_value / 100))
            if meal_value:
                new_contract.meal_allowance = round(new_contract.gross_salary * (meal_value / 100))
            if medical_value:
                new_contract.medical_allowance = round(new_contract.gross_salary * (medical_value / 100))
            if pf_value:
                new_contract.pf_deduction = round(new_contract.gross_salary * (pf_value / 100))
            if company_pf_value:
                new_contract.company_pf_contribution = round(new_contract.pf_deduction * (company_pf_value / 100))
            if festival_bonus_value:
                new_contract.festival_bonus = round(new_contract.gross_salary * (festival_bonus_value / 100))

            new_contract.other_allowance = new_contract.gross_salary - (
                    new_contract.wage + new_contract.hra + new_contract.da + new_contract.travel_allowance + new_contract.meal_allowance + new_contract.medical_allowance)

            rec.employee_id.contract_id = new_contract.id
            rec.employee_id.contract_id.state = 'open'

            vals = {
                'employee_id': rec.employee_id.id,
                'type': rec.hr_contract_update_id.type,
                # 'confirm_date': rec.hr_contract_update_id.confirm_date,
                'effective_date': rec.hr_contract_update_id.effective_date,
                'gross_salary': rec.gross_salary,
                'amount': rec.amount,
                'new_gross_salary': rec.new_gross_salary,
            }
            rec.employee_id.increment_decrement_ids = [(0, 0, vals)]

        self.state = 'approved'

    def cancel_contract_update(self):
        for rec in self:
            rec.state = 'cancel'

    def _compute_total_amt(self):
        for rec in self:
            total_gross_salary = 0
            total_amount = 0
            total_new_gross_salary = 0
            for line in self.hr_contract_update_line_ids:
                if line.gross_salary:
                    total_gross_salary += line.gross_salary
                if line.amount:
                    total_amount += line.amount
                if line.new_gross_salary:
                    total_new_gross_salary += line.new_gross_salary
            self.total_gross_salary = total_gross_salary
            self.total_amount = total_amount
            self.total_new_gross_salary = total_new_gross_salary


class EmployeeContractUpdateLine(models.Model):
    _name = 'hr.contract.update.line'
    _description = "Employee Contract Update Line"
    _rec_name = 'employee_id'

    hr_contract_update_id = fields.Many2one('hr.contract.update', string='HR Contract Update Ref.')
    employee_id = fields.Many2one('hr.employee', string='Employee')
    id_card_no = fields.Char(string="Employee ID")
    department_id = fields.Many2one('hr.department', string="Department")
    job_id = fields.Many2one('hr.job', string="Designation")
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location')
    gross_salary = fields.Float(string='Gross Salary')
    type = fields.Selection([
        ('fixed', 'Fixed'),
        ('percentage', 'Percentage')
    ], required=True, default="fixed", string='Type')
    amount = fields.Float(string='Amount')
    percentage = fields.Float(string='Percentage')
    new_gross_salary = fields.Float(string='New Gross Salary')

    @api.onchange('amount')
    def onchange_amount(self):
        if self.amount:
            for rec in self:
                if rec.hr_contract_update_id.type == 'increment':
                    rec.new_gross_salary = rec.amount + rec.gross_salary
                elif rec.hr_contract_update_id.type == 'decrement':
                    rec.new_gross_salary = rec.gross_salary - rec.amount
                else:
                    rec.new_gross_salary = 0

            if self.amount <= 1:
                return {
                    'warning': {
                        'title': "Something bad happened",
                        'message': "Amount can not be negative",
                    }
                }

    @api.onchange('percentage')
    def _onchange_percentage(self):
        if self.percentage:
            for rec in self:
                if rec.hr_contract_update_id.type == 'increment':
                    rec.new_gross_salary = ((rec.percentage * rec.gross_salary)/100) + rec.gross_salary
                    rec.amount = (rec.percentage * rec.gross_salary) / 100
                elif rec.hr_contract_update_id.type == 'decrement':
                    rec.new_gross_salary = rec.gross_salary - ((rec.percentage * rec.gross_salary)/100)
                    rec.amount = (rec.percentage * rec.gross_salary) / 100
                else:
                    rec.new_gross_salary = 0

            if self.percentage <= 1:
                return {
                    'warning': {
                        'title': "Something bad happened",
                        'message': "Amount can not be negative",
                    }
                }

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        for rec in self:
            if rec.employee_id:
                rec.id_card_no = rec.employee_id.id_card_no
                rec.department_id = rec.employee_id.department_id.id
                rec.job_id = rec.employee_id.job_id.id
                rec.work_location_id = rec.employee_id.work_location_id.id
                rec.gross_salary = rec.employee_id.contract_id.gross_salary

    @api.constrains('type', 'amount', 'percentage')
    def _check_amount_percentage(self):
        for rec in self:
            if rec.type:
                if rec.type == 'fixed':
                    if rec.amount <= 0:
                        raise ValidationError("Amount must be greater then 0.00")
                else:
                    if rec.percentage <= 0:
                        raise ValidationError("Percentage must be greater then 0%")

