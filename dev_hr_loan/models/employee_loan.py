from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime
from dateutil.relativedelta import relativedelta

import math


class employee_loan(models.Model):
    _name = 'employee.loan'
    _description = 'employee.loan'
    _inherit = 'mail.thread'
    _order = 'name desc'

    loan_state = [('draft', 'Draft'),
                  ('request', 'Submit Request'),
                  ('dep_approval', 'HR Approval'),
                  ('hr_approval', 'Accounts Approval'),
                  ('paid', 'Paid'),
                  ('done', 'Done'),
                  ('close', 'Close'),
                  ('reject', 'Reject'),
                  ('cancel', 'Cancel')]

    @api.model
    def _get_employee(self):
        employee_id = self.env['hr.employee'].search([('user_id', '=', self.env.user.id)], limit=1)
        return employee_id

    def _get_employees_domain(self):
        if self.env.user.work_location_id:
            return [('work_location_id', '=', self.env.user.work_location_id.id)]
        else:
            return []

    @api.depends('start_date', 'term')
    def _get_end_date(self):
        for loan in self:
            if loan.start_date and loan.term:
                start_date = self.start_date
                end_date = start_date + relativedelta(months=self.term)
                loan.end_date = end_date.strftime("%Y-%m-%d")
            else:
                loan.end_date = None

    name = fields.Char('Name', default='/', copy=False)
    state = fields.Selection(loan_state, string='State', default='draft', track_visibility='onchange')
    employee_id = fields.Many2one('hr.employee', default=_get_employee, domain=_get_employees_domain, required="1")
    id_card_no = fields.Char(string="Employee ID", size=20, groups="hr.group_hr_user",
                             related='employee_id.id_card_no')
    joining_date = fields.Date(string='Joining Date', related='employee_id.initial_employment_date')
    date_of_confirmation = fields.Date("Confirmation Date", related='employee_id.date_of_confirmation')

    work_location_id = fields.Many2one('stock.location', string='Work/Job Location')
    department_id = fields.Many2one('hr.department', string='Department')
    job_id = fields.Many2one('hr.job', string="Designation")

    hr_manager_id = fields.Many2one('hr.employee', string='Hr Manager')
    manager_id = fields.Many2one('hr.employee', string='Recommended by', required="1")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.user.company_id)
    user_id = fields.Many2one('res.users', string='Request User', default=lambda self: self.env.user)
    # job_id = fields.Many2one('hr.job', string="Job Position")
    date = fields.Date('Apply Date', default=fields.Date.today())
    start_date = fields.Date('Start Date', default=fields.Date.today(), required="1")
    end_date = fields.Date('End Date', compute='_get_end_date')
    term = fields.Integer('EMI/Installment No', compute='compute_term', store='1')
    loan_type_id = fields.Many2one('employee.loan.type', string='Type', required="1")
    payment_method = fields.Selection([('by_payslip', 'By Payslip')], string='Payment Method', default='by_payslip',
                                      required="1")
    loan_amount = fields.Float('Loan Amount', required="1")
    paid_amount = fields.Float('Paid Amount', compute='get_paid_amount')
    remaing_amount = fields.Float('Remaining Amount', compute='get_remaing_amount')
    installment_amount = fields.Float('EMI/Installment Amount', compute='compute_inst_amt', store='1')
    loan_url = fields.Char('URL', compute='get_loan_url')
    is_apply_interest = fields.Boolean('Apply Interest')
    interest_type = fields.Selection([('liner', 'Liner'), ('reduce', 'Reduce')], string='Interest Type')
    interest_rate = fields.Float(string='Interest Rate')
    interest_amount = fields.Float('Interest Amount', compute='get_interest_amount')
    extra_in_amount = fields.Float('Extra Int. Amount', compute='get_extra_interest')
    n_paid_amount = fields.Float(related='paid_amount', string='Paid Amount', store=True)
    n_extra_in_amount = fields.Float(related='extra_in_amount', string='Extra Interest Amount', store=True)
    n_interest_amount = fields.Float(related='interest_amount', string='Interest Amount', store=True)
    n_remaing_amount = fields.Float(related='remaing_amount', string='Remaining Amount', store=True)
    # ins_interest_amount = fields.Float('Installment Interest Amount', compute='get_install_interest_amount')
    installment_lines = fields.One2many('installment.line', 'loan_id', string='Installments', )
    notes = fields.Text('Loan Reason', required="1")
    is_close = fields.Boolean('IS close', compute='is_ready_to_close')
    move_id = fields.Many2one('account.move', string='Journal Entry')

    loan_document_line_ids = fields.One2many('dev.loan.document', 'loan_id')
    installment_count = fields.Integer(compute='get_interest_count')
    is_dm = fields.Boolean('Department Manager', compute='is_department_manager')
    reject_reason = fields.Text('Reject Reason', copy=False)
    loan_no = fields.Integer('Loan No')
    distributed_by = fields.Selection([
        ('term', 'EMI/Installment No'),
        ('inst', 'EMI/Installment Amount'),
    ], string="Distributed By", default="term")
    partner_id = fields.Many2one('res.partner', string='Private Address', related='employee_id.address_home_id')
    journal_id = fields.Many2one('account.journal', string='Journal')
    debit_loan_account = fields.Many2one('account.account', string='Loan Debit Account')
    debit_interest_account = fields.Many2one('account.account', string='Interest Debit Account')
    credit_loan_account = fields.Many2one('account.account', string='Loan Credit Account')
    is_revised = fields.Boolean('Is Revised?')
    #------------
    current_balance = fields.Float('Current PF Balance', default=0.0)
    eligible_amount = fields.Float('Eligible Amount', default=0.0)
    current_loan = fields.Float('Current Loan', default=0.0)
    applicable_amount = fields.Float('Applicable Amount', default=0.0)
    requested_amount = fields.Float('Requested Amount', default=0.0)
    approved_amount = fields.Float('Approved Amount', default=0.0)
    is_apply_top_up = fields.Boolean('Is Top-Up Apply?')

    def send_loan_detail(self):
        if self.employee_id and self.employee_id.work_email:
            template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
                                                                         'dev_employee_loan_detail_send_mail')

            template_id = self.env['mail.template'].browse(template_id[1])
            template_id.send_mail(self.ids[0], True)
        return True

    @api.depends('employee_id', 'manager_id', 'state')
    def is_department_manager(self):
        for loan in self:
            if loan.manager_id:
                if loan.manager_id.user_id.id == self.env.user.id:
                    loan.is_dm = True
                else:
                    loan.is_dm = False
            else:
                loan.is_dm = False

    @api.onchange('interest_rate', 'interest_type')
    def onchange_term_interest_type(self):
        if self.loan_type_id:
            # self.term = self.loan_type_id.loan_term
            self.interest_rate = self.loan_type_id.interest_rate
            self.interest_type = self.loan_type_id.interest_type

    @api.depends('remaing_amount')
    def is_ready_to_close(self):
        for loan in self:
            if loan.remaing_amount <= 0 and loan.state == 'done':
                loan.is_close = True
            else:
                loan.is_close = False

    @api.depends('installment_lines')
    def get_paid_amount(self):
        for loan in self:
            amt = 0
            for line in loan.installment_lines:
                if line.is_paid:
                    if line.is_skip:
                        amt += line.ins_interest
                    else:
                        amt += line.total_installment

            loan.paid_amount = amt

    def compute_installment(self):
        vals = []
        loan_amt = self.loan_amount
        installment_amt = 0
        for i in range(0, self.term):
            date = self.start_date + relativedelta(months=i)
            amount = self.loan_amount
            interest_amount = 0.0
            ins_interest_amount = 0.0
            if self.is_apply_interest:
                amount = self.loan_amount
                interest_amount = (amount * self.term / 12 * self.interest_rate) / 100

                if self.interest_rate and self.loan_amount and self.interest_type == 'reduce':
                    amount = self.loan_amount - self.installment_amount * i
                    interest_amount = (amount * self.term / 12 * self.interest_rate) / 100
                ins_interest_amount = interest_amount / self.term

            if loan_amt > self.installment_amount:
                installment_amt = self.installment_amount
                loan_amt = loan_amt - installment_amt
            else:
                installment_amt = loan_amt
            vals.append((0, 0, {
                'name': 'INS - ' + self.name + ' - ' + str(i + 1),
                'employee_id': self.employee_id and self.employee_id.id or False,
                'date': date,
                'amount': amount,
                'interest': interest_amount,
                'installment_amt': installment_amt,
                'ins_interest': ins_interest_amount,
            }))
        if self.installment_lines:
            for l in self.installment_lines:
                l.unlink()
        self.installment_lines = vals

    @api.depends('paid_amount', 'loan_amount', 'interest_amount', 'extra_in_amount')
    def get_remaing_amount(self):
        for loan in self:
            loan.remaing_amount = (loan.loan_amount + loan.interest_amount + loan.extra_in_amount) - loan.paid_amount

    @api.depends('installment_lines')
    def get_interest_count(self):
        for loan in self:
            if loan.installment_lines:
                loan.installment_count = len(loan.installment_lines)
            else:
                loan.installment_count = 0

    @api.depends('installment_lines', 'paid_amount')
    def get_extra_interest(self):
        for loan in self:
            amount = 0
            for installment in loan.installment_lines:
                if installment.is_skip:
                    amount += installment.ins_interest
            loan.extra_in_amount = amount

    @api.depends('loan_amount', 'interest_rate', 'is_apply_interest')
    def get_interest_amount(self):
        for loan in self:
            if loan.is_apply_interest:
                if loan.interest_rate and loan.loan_amount and loan.interest_type == 'liner':
                    loan.interest_amount = (loan.loan_amount * loan.term / 12 * loan.interest_rate) / 100
                elif loan.interest_rate and loan.loan_amount and loan.interest_type == 'reduce':
                    loan.interest_amount = (loan.remaing_amount * loan.term / 12 * loan.interest_rate) / 100
                    amt = 0.0
                    for line in loan.installment_lines:
                        amt += line.ins_interest
                    if amt:
                        loan.interest_amount = amt
                else:
                    raise ValidationError("Loan Amount must be given.")
            else:
                loan.interest_amount = 0.0

    # @api.depends('interest_amount')
    # def get_install_interest_amount(self):
    #     for loan in self:
    #         if loan.is_apply_interest:
    #             if loan.interest_amount and loan.term:
    #                 loan.ins_interest_amount = loan.interest_amount / loan.term

    @api.onchange('interest_type', 'interest_rate')
    def onchange_interest_rate_type(self):
        if self.interest_type and self.is_apply_interest:
            if self.interest_rate != self.loan_type_id.interest_rate:
                self.interest_rate = self.loan_type_id.interest_rate
            if self.interest_type != self.loan_type_id.interest_type:
                self.interest_type = self.loan_type_id.interest_type

    @api.depends('term')
    def get_loan_url(self):
        for loan in self:
            if loan.term:
                base_url = self.env['ir.config_parameter'].get_param('web.base.url', default='http://localhost:8069')
                if base_url:
                    base_url += '/web/login?db=%s&login=%s&key=%s#id=%s&model=%s' % (
                        self._cr.dbname, '', '', loan.id, 'employee.loan')
                    loan.loan_url = base_url
            else:
                loan.loan_url = ''

    @api.depends('distributed_by', 'loan_amount', 'installment_amount')
    def compute_term(self):
        for loan in self:
            if loan.distributed_by == 'inst':
                if loan.loan_amount and loan.installment_amount:
                    loan.term = math.ceil(loan.loan_amount / loan.installment_amount)
                else:
                    loan.term = 0.0
            else:
                pass

    @api.depends('distributed_by', 'term', 'loan_amount')
    def compute_inst_amt(self):
        for loan in self:
            if loan.distributed_by == 'term':
                if loan.loan_amount and loan.term:
                    loan.installment_amount = loan.loan_amount / loan.term
                else:
                    loan.installment_amount = 0.0
            else:
                pass

    # @api.constrains('employee_id')
    # def _check_loan(self):
    #     now = datetime.now()
    #     year = now.year
    #     s_date = str(year) + '-01-01'
    #     e_date = str(year) + '-12-01'
    #
    #     loan_ids = self.search(
    #         [('employee_id', '=', self.employee_id.id), ('date', '<=', e_date), ('date', '>=', s_date)])
    #     loan = len(loan_ids)
    #     if loan > self.employee_id.loan_request:
    #         raise ValidationError("You can create maximum %s loan" % self.employee_id.loan_request)

    @api.constrains('loan_amount', 'term', 'loan_type_id', 'employee_id.loan_request')
    def _check_loan_amount_term(self):
        for loan in self:
            if loan.loan_amount <= 0:
                raise ValidationError("Loan Amount must be greater 0.00")
            elif loan.loan_amount > loan.loan_type_id.loan_limit:
                raise ValidationError("Your can apply only %s amount loan" % loan.loan_type_id.loan_limit)

            if loan.term <= 0:
                raise ValidationError("Loan Term must be greater %s" % loan.term)
            # elif loan.term > loan.loan_type_id.loan_term:
            #     raise ValidationError("Loan Term Limit for Your loan is %s months" % loan.loan_type_id.loan_term)

    @api.onchange('loan_type_id')
    def _onchange_loan_type(self):
        if self.loan_type_id:
            # self.term = self.loan_type_id.loan_term
            self.is_apply_interest = self.loan_type_id.is_apply_interest
            self.is_apply_top_up = self.loan_type_id.is_apply_top_up
            if self.is_apply_interest:
                self.interest_rate = self.loan_type_id.interest_rate
                self.interest_type = self.loan_type_id.interest_type

            self.journal_id = self.loan_type_id.journal_id
            self.debit_loan_account = self.loan_type_id.loan_account
            self.debit_interest_account = self.loan_type_id.interest_account

    @api.onchange('employee_id')
    def onchange_employee_id(self):
        if self.employee_id:
            self.work_location_id = self.employee_id.work_location_id.id
            self.department_id = self.employee_id and self.employee_id.department_id and \
                                 self.employee_id.department_id.id or False
            self.job_id = self.employee_id and self.employee_id.job_id and \
                                 self.employee_id.job_id.id or False

            self.manager_id = self.department_id and self.department_id.manager_id and \
                              self.department_id.manager_id.id or self.employee_id.parent_id.id or False,

            # self.job_id = self.employee_id.job_id and self.employee_id.job_id.id or False,
            #----------------------
            balance_data= self.env['hr.employee.pf']._get_pf_emp_balance(self.date, self.employee_id)
            if balance_data:
                self.current_balance = balance_data['salary_pf'] + balance_data['salary_cpf'] + balance_data['profit_pf'] + balance_data['profit_cpf']

            if self.loan_type_id.pf_policy_id:
                eligible_data = self.env['hr.employee.pf']._get_eligible_emp_loan_amount(self.date, self.employee_id, self.loan_type_id.pf_policy_id)
                if eligible_data:
                    self.eligible_amount = eligible_data['salary_pf'] + eligible_data['salary_cpf'] + eligible_data['profit_pf'] + eligible_data['profit_cpf']
                else:
                    self.eligible_amount = 0
            else:
                self.eligible_amount = self.loan_type_id.loan_limit


            loan_data = self._get_emp_loan_balance(self.date, self.employee_id)
            if loan_data:
                self.current_loan = loan_data['remaining_amount']
            else:
                self.current_loan = 0

            self.applicable_amount = self.eligible_amount - self.current_loan

    def action_send_request(self):
        if not self.manager_id:
            raise ValidationError(_('Please Select Department manager'))
        self.state = 'request'
        if not self.installment_lines:
            self.compute_installment()

        # comment for speedup
        # if self.manager_id and self.manager_id.work_email:
        #     template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
        #                                                                  'dev_dep_manager_request')
        #     template_id = self.env['mail.template'].browse(template_id[1])
        #     template_id.write({'email_to': self.manager_id.work_email})
        #     template_id.send_mail(self.ids[0], True)
        return True

    def get_hr_manager_email(self):
        group_id = self.env['ir.model.data'].get_object_reference('hr', 'group_hr_manager')[1]
        group_ids = self.env['res.groups'].browse(group_id)
        email = ''
        if group_ids:
            employee_ids = self.env['hr.employee'].search([('user_id', 'in', group_ids.users.ids)])
            for emp in employee_ids:
                if email:
                    email = email + ',' + str(emp.work_email)
                else:
                    email = emp.work_email
        return email

    def dep_manager_approval_loan(self):
        self.state = 'dep_approval'
        # comment for speedup
        # email = self.get_hr_manager_email()
        # if email:
        #     template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
        #                                                                  'dev_hr_manager_request')
        #     template_id = self.env['mail.template'].browse(template_id[1])
        #     template_id.write({'email_to': email})
        #     template_id.send_mail(self.ids[0], True)
        return True

    def dep_manager_reject_loan(self):
        self.state = 'reject'
        # comment for speedup
        # if self.employee_id.work_email:
        #     template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
        #                                                                  'dep_manager_reject_loan')
        #
        #     template_id = self.env['mail.template'].browse(template_id[1])
        #     template_id.write({'email_to': self.employee_id.work_email})
        #     template_id.send_mail(self.ids[0], True)
        return True

    def hr_manager_approval_loan(self):
        self.state = 'hr_approval'
        employee_id = self.env['hr.employee'].search([('user_id', '=', self.env.user.id)], limit=1)
        self.hr_manager_id = employee_id and employee_id.id or False
        # comment for speedup
        # if self.employee_id.work_email and self.hr_manager_id:
        #     template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
        #                                                                  'hr_manager_confirm_loan')
        #
        #     template_id = self.env['mail.template'].browse(template_id[1])
        #     template_id.write({'email_to': self.employee_id.work_email})
        #     template_id.send_mail(self.ids[0], True)
        return True

    def hr_manager_reject_loan(self):
        self.state = 'reject'
        employee_id = self.env['hr.employee'].search([('user_id', '=', self.env.user.id)], limit=1)
        self.hr_manager_id = employee_id and employee_id.id or False

        # comment for speedup
        # if self.employee_id.work_email and self.hr_manager_id:
        #     template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
        #                                                                  'hr_manager_reject_loan')
        #
        #     template_id = self.env['mail.template'].browse(template_id[1])
        #     template_id.write({'email_to': self.employee_id.work_email})
        #     template_id.send_mail(self.ids[0], True)
        return True

    def action_close_loan(self):
        self.state = 'close'
        # comment for speedup
        # if self.employee_id.work_email and self.hr_manager_id:
        #     template_id = self.env['ir.model.data'].get_object_reference('dev_hr_loan',
        #                                                                  'hr_manager_closed_loan')
        #
        #     template_id = self.env['mail.template'].browse(template_id[1])
        #     template_id.write({'email_to': self.employee_id.work_email})
        #     template_id.send_mail(self.ids[0], True)
        return True

    def cancel_loan(self):
        self.state = 'cancel'

    def set_to_draft(self):
        self.state = 'draft'
        self.hr_manager_id = False

    def paid_loan(self):
        if not self.employee_id.address_home_id:
            # if not self.employee_id.p_address_id:
            raise ValidationError(_('Employee Private Address is not selected in Employee Form !!!'))
        else:
            partner_id = self.employee_id.address_home_id.id

        if not self.journal_id:
            raise ValidationError(_('Required Journal !!!'))
        if not self.debit_loan_account:
            raise ValidationError(_('Required Debit account !!!'))
        if not self.credit_loan_account:
            raise ValidationError(_('Required Credit account !!!'))

        if self.loan_amount <= 0:
            raise ValidationError(_('Required Loan amount !!!'))

        self.state = 'paid'

        self.env.cr.execute(
            (
                'SELECT loan_no FROM employee_loan WHERE employee_id = %s ORDER BY loan_no DESC LIMIT 1') % self.employee_id.id
        )

        loan_no = self.env.cr.fetchone()[0]

        if loan_no:
            self.loan_no = loan_no + 1
        else:
            self.loan_no = 1
        vals = {
            'date': self.date,
            'ref': self.name,
            'journal_id': self.loan_type_id.journal_id and self.loan_type_id.journal_id.id,
            'company_id': self.env.user.company_id.id,
            'partner_id': partner_id,
            'location_id': self.work_location_id and self.work_location_id.id
        }
        acc_move_id = self.env['account.move'].create(vals)
        lst = []
        # ------------------ credit part

        ##self.loan_type_id and self.loan_type_id.loan_account.id,
        lst.append((0, 0, {
            'account_id': self.credit_loan_account and self.credit_loan_account.id,
            'partner_id': self.employee_id.address_home_id and self.employee_id.address_home_id.id or False,
            'name': self.name,
            'credit': self.loan_amount,
        }))

        # if self.interest_amount:
        #     lst.append((0, 0, {
        #         'account_id': self.loan_type_id and self.loan_type_id.interest_account.id,
        #         'partner_id': self.employee_id.address_home_id and self.employee_id.address_home_id.id or False,
        #         'name': str(self.name) + ' - ' + 'Interest',
        #         'credit': self.interest_amount or 0.0,
        #     }))

        # credit_account = False
        # if self.employee_id.address_home_id and self.employee_id.address_home_id.property_account_payable_id:
        #     credit_account = self.employee_id.address_home_id.property_account_payable_id.id or False

        # ------------------ debit part
        debit_amount = self.loan_amount
        # if self.interest_amount:
        #     debit_amount += self.interest_amount

        lst.append((0, 0, {
            'account_id': self.loan_type_id and self.loan_type_id.loan_account.id,
            'partner_id': self.employee_id.address_home_id and self.employee_id.address_home_id.id or False,
            'name': '/',
            'debit': debit_amount,
        }))
        acc_move_id.line_ids = lst
        if acc_move_id:
            self.move_id = acc_move_id.id

    def view_journal_entry(self):
        if self.move_id:
            return {
                'view_mode': 'form',
                'res_id': self.move_id.id,
                'res_model': 'account.move',
                'view_type': 'form',
                'type': 'ir.actions.act_window',
            }

    def action_done_loan(self):
        self.state = 'done'

    @api.model
    def create(self, vals):
        if vals.get('name', '/') == '/':
            vals['name'] = self.env['ir.sequence'].next_by_code(
                'employee.loan') or '/'
        return super(employee_loan, self).create(vals)

    def copy(self, default=None):
        if default is None:
            default = {}
        default['name'] = '/'
        return super(employee_loan, self).copy(default=default)

    def unlink(self):
        for loan in self:
            if loan.state != 'draft':
                raise ValidationError(_('Loan delete in draft state only !!!'))
        return super(employee_loan, self).unlink()

    def action_view_loan_installment(self):
        action = self.env.ref('dev_hr_loan.action_installment_line').read()[0]

        installment = self.mapped('installment_lines')
        if len(installment) > 1:
            action['domain'] = [('id', 'in', installment.ids)]
        elif installment:
            action['views'] = [(self.env.ref('dev_hr_loan.view_loan_emi_form').id, 'form')]
            action['res_id'] = installment.id
        return action

    def _get_emp_loan_balance(self, date, emp):
        loan_rows = self.env['employee.loan'].sudo().search([('date', '<=', date), ('state', '=', 'done')])
        loan_amount = 0
        paid_amount = 0
        remaining_amount = 0
        for rec in loan_rows:
            loan_amount += rec.loan_amount
            paid_amount += rec.paid_amount
            remaining_amount += rec.remaing_amount

        dict_data = {
            'loan_amount': loan_amount,
            'paid_amount': paid_amount,
            'remaining_amount': remaining_amount
        }
        return dict_data