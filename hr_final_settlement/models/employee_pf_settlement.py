# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from num2words import num2words
from itertools import groupby


class EmployeePFSettlement(models.Model):
    _name = 'employee.pf.settlement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Employee PF Settlement"
    _rec_name = "employee_id"
    _order = "id desc"

    name = fields.Char(string='Doc Ref.', copy=False, tracking=True)
    # name = fields.Char(string='Name', copy=False, tracking=True, default=lambda self: _('New'))
    date_requested = fields.Datetime(string="Creation Date", default=fields.Datetime.now)
    employee_id = fields.Many2one('hr.employee', string='Employee')
    company_id = fields.Many2one('res.company', string='Company')
    department_id = fields.Many2one('hr.department', string="Department")
    old_empid = fields.Char(string="Employee ID")
    work_location_id = fields.Many2one('stock.location', string='Work/Job Location')
    job_position = fields.Many2one('hr.job', string="Designation")
    initial_employment_date = fields.Date(string='Date of Joining')
    length_of_service = fields.Char(string='Length of Service')
    separation_type_id = fields.Many2one('hr.employee.job.separation.type', string='Separation Type') #will delete late
    last_day_of_work = fields.Date(string="Last Day of Work", tracking=True)
    ref_id = fields.Many2one('hr.resignation', string='Separation Reference')
    resignation_type_id = fields.Many2one('hr.separation.type.settings', string='Separation Type', related='ref_id.resignation_type_id')
    date_of_separation = fields.Date(string="Date of Separation", tracking=True, related='ref_id.resign_confirm_date')

    _sql_constraints = [
        ('unique_employee_name', 'unique (name)', 'Name should not be same!')]

    notice_served = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
    ], string="Notice Served", default='yes', track_visibility='onchange', copy=False)
    notice_period = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'N/A'),
    ], string="Notice Period(Given)", default='no', track_visibility='onchange', copy=False)
    notice_period_days = fields.Char(string="Notice Period Days")
    deduction_value = fields.Integer(string="Deduction(%)")
    date_of_notice = fields.Date(string="Date of Notice", tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Submitted'),
        ('account', 'Accounts Clearance'),
        ('admin', 'Admin Clearance'),
        ('hr', 'HR Clearance'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string="State", default='draft', track_visibility='onchange', copy=False)

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        for rec in self:
            if rec.employee_id:
                rec.work_location_id = rec.employee_id.work_location_id.id
                rec.company_id = rec.employee_id.company_id.id
                rec.department_id = rec.employee_id.department_id.id
                rec.old_empid = rec.employee_id.id_card_no
                rec.job_position = rec.employee_id.job_id.id
                rec.initial_employment_date = rec.employee_id.initial_employment_date
                rec.length_of_service = rec.employee_id.length_of_service
                rec.gross_salary = rec.employee_id.contract_id.gross_salary
                rec.emp_id_email = rec.employee_id.work_email
                rec.emp_id_passport = rec.employee_id.passport_id
                rec.emp_id_nid = rec.employee_id.nid
                rec.emp_id_mobile = rec.employee_id.contact_no
                rec.outgoing_emp_id = rec.employee_id.id

        for rec in self:
            att_obj = self.env['attendance.sheet'].search(
                [('employee_id', '=', rec.employee_id.id), ('date_from', '<=', rec.last_day_of_work),
                 ('date_to', '>=', rec.last_day_of_work), ('state', '=', 'done')], limit=1)

            if rec.employee_id:
                no_of_notice_period = self.env['hr.resignation'].search([('employee_id', '=', self.employee_id.id), ('state', '=', 'approved')], order='resign_confirm_date desc', limit = 1)
                for notice in no_of_notice_period:
                    self.last_day_of_work = notice.expected_revealing_date
                    self.notice_period = 'yes'
                    self.notice_period_days = notice.notice_period
                    self.deduction_value = notice.deduction
                    self.ref_id = notice.id


    def _compute_amount_in_word(self,grand_total):
        for rec in self:
            amount_in_words = "".join(num2words(grand_total, lang='en_IN').title().replace("-", " ")).replace(",", "") + " Taka Only"
            return amount_in_words

    def _convertnumber_in_month(self,month):
        month = dict(self._fields['month'].selection).get(month)
        return month

    def unlink(self):
        for loan in self:
            if loan.state not in ('draft'):
                raise UserError(
                    'You cannot delete a settlement which is confirmed')
        return super(EmployeePFSettlement, self).unlink()

    def _default_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    def action_cancel(self):
        for records in self:
            if self.state == 'done':
                if self.employee_id.final_settlement_status:
                    raise UserError('You cannot cancel this record. At first cancel final settlement record of this employee')
                else:
                    records.employee_id.pf_settlement_status = False
                    records.sudo().write({'state': 'cancel'})
            else:
                records.sudo().write({'state': 'cancel'})
    #
    # def action_it_approve(self):
    #     for records in self:
    #         records.sudo().write({'state': 'it'})

    def action_submit(self):
        for records in self:
            # records.name = self.env['ir.sequence'].get('hr_settelement_code')
            records.sudo().write({'state': 'confirm'})

    def action_hr_approve(self):
        for records in self:
            records.sudo().write({'state': 'hr'})

    # def action_concerned_dept_approve(self):
    #     for records in self:
    #         records.sudo().write({'state': 'concerned_dept'})

    def action_accounts_approve(self):
        for records in self:
            records.sudo().write({'state': 'account'})

    def action_admin_approve(self):
        for records in self:
            records.sudo().write({'state': 'admin'})

    def action_done(self):
        for records in self:
            records.sudo().write({'state': 'done'})
            records.employee_id.pf_settlement_status = True
            # if records.separation_type_id.employee_archive:
            #     # records.employee_id.contract_id.state = 'cancel'
            #     records.employee_id.pf_settlement_status = True

    def _compute_employee_pf(self):
        for records in self:
            records.pf_count = self.env['hr.employee.pf'].search_count([('employee_id', '=', records.employee_id.id)])

    pf_count = fields.Integer(string="Loan Count", compute='_compute_employee_pf')

    def act_current_employee_pf(self):
        tree_view_id = self.env.ref('hr_payroll.hr_employee_pf_details_tree_form').id
        return {
            'name': "PF Details",
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee.pf',
            'view_type': 'form',
            'view_mode': 'tree,form',
            'res_id': False,
            'context': False,
            'target': 'current',
            'domain': [('employee_id', '=', self.employee_id.id)],
        }


class EmployeeSattlementReport(models.AbstractModel):
    _name = 'report.hr_final_settlement.final_pf_settlement_sheet_view'
    # _inherit = 'employee.pf.settlement'
    # _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Employee Settlement Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        pf_settle_object = self.env['employee.pf.settlement'].browse(docids)

        employee_id = pf_settle_object.employee_id

        data_sql = """
                    select hep.year,hep.month,hep.pf_amount,he.id, he.name,hc.gross_salary from hr_employee_pf hep 
                    JOIN hr_employee he ON he.id = hep.employee_id
                    left join hr_contract hc on hc.name=he.name
                    where he.id={0}
                    order by hep.month asc
                    """.format(employee_id.id)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        # define a fuction for key
        def key_func(k):
            return k['year']

        data_list = sorted(data_list, key=key_func)

        final_data_list = []

        for key, value in groupby(data_list, key_func):

            vals = {
                key: list(value)
            }
            final_data_list.append(vals)

        pf_obj = self.env['hr.employee.pf']

        emp_pf_obj = pf_obj.search([('employee_id', '=', employee_id.id)], order='year asc', limit=1)

        tpf_membership = ''

        if emp_pf_obj:
            tpf_membership = "{0}-{1}".format(dict(emp_pf_obj._fields['month'].selection).get(emp_pf_obj.month), emp_pf_obj.year)

        return {
            'doc_ids': docids,
            'doc_model': 'employee.pf.settlement',
            'docs': pf_settle_object,
            'data': data,
            'csr': final_data_list,
            'tpf_membership': tpf_membership,
            'pf_obj': pf_obj,
        }



