# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
#from bs_lib.service import app_constant, common
#from bs_lib.application import utility
import calendar
from datetime import datetime, date
#month_dict = dict(app_constant.month_selection)
from odoo.exceptions import UserError, ValidationError
import pandas as pd

class PFInterestDisburse(models.Model):
    _name = "pf.interest.disburse"
    _description = "pf.interest.disburse"
    _inherit = ['mail.thread', 'mail.activity.mixin']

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

    interest_disburse_type = [
        ('weighted_avg', 'Weighted Average'),
        ('opening_closing_balance', 'Opening Closing Balance'),
        ('normal_avg', 'Normal Average')
    ]
    STATE = [
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('disbursed', 'Disbursed')
    ]
    SOURCE_TYPE = [
        ('interest', 'Profit'),
        ('forfeiture', 'Forfeiture')
    ]

    fiscalyear_id = fields.Many2one('account.fiscal.year', required=True, string='Fiscal Year')

    state = fields.Selection(selection=STATE, default='draft', track_visibility='onchange')
    name = fields.Char(string='Name', default='New', readonly=True, store=True)
    date_from = fields.Date(string="From", required=True, readonly=True, states={'draft': [('readonly', False)]}, track_visibility='onchange')
    date_to = fields.Date(string="To", required=True, readonly=True, states={'draft': [('readonly', False)]}, track_visibility='onchange')
    #year = fields.Selection(selection=app_constant.year_selection, string="Year", default=date.today().year, required=True, readonly=True, states={'draft': [('readonly', False)]}, track_visibility='onchange')
    #month = fields.Selection(selection=app_constant.month_selection, string="Month", required=True, readonly=True, states={'draft': [('readonly', False)]})
    year = fields.Selection(get_years, default=str(datetime.today().year), string='Year', required=True)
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
    ], string='Month', required=True)
    month_count = fields.Integer(string='Number of Month', default=0)
    notes = fields.Text(string='Notes')

    interest_type = fields.Selection(selection=interest_disburse_type, string='Profit Type', readonly=True, states={'draft': [('readonly', False)]})
    pf_board_id = fields.Many2one(comodel_name="pf.provident.board", string="Board", index=True, readonly=True, states={'draft': [('readonly', False)]}, track_visibility='onchange') #required=True,
    interest_disburse_line_monthly = fields.One2many(comodel_name='pf.interest.disburse.line.monthly', inverse_name='pf_interest_id', string='Monthly Contribution Lines', copy=False, auto_join=True, readonly=True)
    interest_disburse_line_yearly = fields.One2many(comodel_name='pf.interest.disburse.line.yearly', inverse_name='pf_interest_id', string='Yearly Contribution Lines', copy=False, auto_join=True, readonly=True)
    interest_disburse_line = fields.One2many(comodel_name='pf.interest.disburse.line', inverse_name='pf_interest_id', string='Disburse Lines', copy=False, auto_join=True, readonly=True)
    date_disburse = fields.Date(string='Disburse Date', readonly=True, track_visibility='onchange')
    amount_interest = fields.Float(string="Profit Amount", required=True, readonly=True,
                                   states={'draft': [('readonly', False)]}, track_visibility='onchange')

    #------
    pf_contribution = fields.Float(string='PF Contribution (Average)', default=0.0, compute="_compute_total_contribution", store = True)
    cpf_contribution = fields.Float(string='CPF Contribution (Average)', default=0.0, compute="_compute_total_contribution", store = True)
    total_contribution = fields.Float(string='Total Contribution (Average)', default=0.0, compute="_compute_total_contribution", store=True)

    pf_interest = fields.Float(string='PF Profit', default=0.0, compute="_compute_total_profit", store=True)
    cpf_interest = fields.Float(string='CPF Profit', default=0.0, compute="_compute_total_profit", store=True)
    total_interest = fields.Float(string='Total Profit', default=0.0, compute="_compute_total_profit", store=True)
    diff_interest = fields.Float(string='Profit Difference', default=0.0, compute="_compute_profit_diff")
    is_profit_distribution = fields.Boolean(string='Is Profit Distribution?', default=False)

    @api.depends('interest_disburse_line_yearly')
    def _compute_total_contribution(self):
        for rec in self:
            rec.pf_contribution = sum(rec.interest_disburse_line_yearly.mapped('balance_net_pf_amt'))
            rec.cpf_contribution = sum(rec.interest_disburse_line_yearly.mapped('balance_net_cpf_amt'))
            rec.total_contribution = rec.pf_contribution + rec.cpf_contribution

            rec.pf_interest = sum(rec.interest_disburse_line_monthly.mapped('interest_pf'))
            rec.cpf_interest = sum(rec.interest_disburse_line_monthly.mapped('interest_cpf'))
            rec.total_interest = rec.pf_interest + rec.cpf_interest

    @api.depends('interest_disburse_line_yearly.interest_pf', 'interest_disburse_line_yearly.interest_cpf')
    def _compute_total_profit(self):
        for rec in self:
            rec.pf_interest = sum(rec.interest_disburse_line_yearly.mapped('interest_pf'))
            rec.cpf_interest = sum(rec.interest_disburse_line_yearly.mapped('interest_cpf'))
            rec.total_interest = rec.pf_interest + rec.cpf_interest

    @api.depends('amount_interest', 'total_interest')
    def _compute_profit_diff(self):
        for rec in self:
            rec.diff_interest = rec.amount_interest - rec.total_interest
            #rec.is_profit_distribution = False

    @api.onchange('fiscalyear_id')
    def onchange_fiscalyear(self):
        if self.fiscalyear_id:
            self.date_from = self.fiscalyear_id.date_from
            self.date_to = self.fiscalyear_id.date_to
            self.year = self.date_to.strftime("%Y")
            self.month = self.date_to.strftime("%m")
        else:
            self.date_from = None
            self.date_to = None
            self.year = None
            self.month = None

    @api.onchange('date_from', 'date_to')
    def onchange_date_from_to(self):
        if self.date_from and self.date_to:
            month_list = pd.period_range(start=self.date_from, end=self.date_to, freq='M')
            month_list = [month.strftime("%Y-%m") for month in month_list]
            self.month_count = len(month_list)
        else:
            self.month_count = 0

    @api.onchange('month', 'year', 'pf_board_id')
    def _set_name(self):
        if self.month and self.year and self.pf_board_id:
            month = self.month
            name = _('Profit Disbursement of %s-%s for %s.') % (month, self.year, self.pf_board_id.name)
            self.name = name

    def disburse_interest(self):
        year = self.year
        month = self.month
        pf_obj = self.env['hr.employee.pf'].sudo()
        for line in self.interest_disburse_line_yearly:
            interest_pf = line.interest_pf
            interest_cpf = line.interest_cpf

            pf_obj.create([{
                'employee_id': line.employee_id.id,
                'year': str(year),
                'month': str(month),
                'pf_amount': interest_pf,
                'cpf_amount': interest_cpf,
                'contribution_type': 'profit'
            }])


        # for line in self.interest_disburse_line:
        #     line.unlink()
        # pf_profiles, PFLoanLines, profit_disbursement_policy = self._get_pf_data()
        # total_balance = 0
        # disburse_lines = []
        # for profile in pf_profiles:
        #     loan_lines = PFLoanLines.filtered(lambda x: x.pf_profile_id.id == profile.id)
        #     eligible_amount = self._get_eligible_amount(loan_lines=loan_lines, profile=profile) if loan_lines else False
        #     if loan_lines and eligible_amount:
        #         total_balance += eligible_amount if eligible_amount > 0 else 0
        #     else:
        #         total_balance += profile.balance_current
        #
        # for profile in pf_profiles:
        #     mn = int(self.month)
        #     yr = self.year
        #     loan_lines = PFLoanLines.filtered(lambda x: x.pf_profile_id.id == profile.id)
        #     interest_emp = (profile.employee_current_balance / total_balance) * self.amount_interest
        #     interest_company = (profile.company_current_balance / total_balance) * self.amount_interest
        #     eligible_amount = self._get_eligible_amount(loan_lines=loan_lines, profile=profile) if loan_lines else False
        #     loaned_interest = ((eligible_amount / total_balance) * self.amount_interest) / 2 if eligible_amount and eligible_amount > 0 else False
        #     disburse_lines.append((0, 0, {
        #         'employee_id': profile.employee_id.id,
        #         'pf_profile_id': profile.id,
        #         'balance_opening': profile.balance_current,
        #         'interest_emp': interest_emp if not loaned_interest else loaned_interest,
        #         'interest_company': interest_company if not loaned_interest else loaned_interest
        #     }))
        #     if profile.is_interest_free and profit_disbursement_policy == 'forfeiture':
        #         self.env['pf.forfeiture.contribution'].create({
        #             'pf_profile_id': profile.id,
        #             'year_contribution': yr,
        #             'month_contribution': str(mn),
        #             'balance': interest_emp + interest_company if not loaned_interest else loaned_interest * 2,
        #             'contribution_source': 'interest',
        #             'contribution_type': 'debit'
        #         })
        #     else:
        #         self.env['pf.contribution'].create({
        #             'pf_profile_id': profile.id,
        #             'year_contribution': yr,
        #             'month_contribution': str(mn),
        #             'contribution_employee': interest_emp if not loaned_interest else loaned_interest,
        #             'contribution_company': interest_company if not loaned_interest else loaned_interest,
        #             'month_opening_balance': profile.balance_current,
        #             'contribution_type': 'interest'
        #         }) #, 'interest_disburse_line': disburse_lines
        self.write({'state': 'disbursed', 'date_disburse': fields.Date.today()})

    def confirm(self):
        if self.diff_interest != 0:
            self.set_profit_distribution()

        self.write({'state': 'confirm'})
        # for line in self.interest_disburse_line:
        #     line.unlink()
        # pf_profiles, PFLoanLines, profit_disbursement_policy = self._get_pf_data()
        # total_balance = 0
        # disburse_lines = []
        # for profile in pf_profiles:
        #     profile.update_balance()
        #     loan_lines = PFLoanLines.filtered(lambda x: x.pf_profile_id.id == profile.id)
        #     eligible_amount = self._get_eligible_amount(loan_lines=loan_lines, profile=profile) if loan_lines else False
        #     if loan_lines and eligible_amount:
        #         total_balance += eligible_amount if eligible_amount > 0 else 0
        #     else:
        #         total_balance += profile.balance_current
        # for profile in pf_profiles:
        #     loan_lines = PFLoanLines.filtered(lambda x: x.pf_profile_id.id == profile.id)
        #     interest_emp = (profile.employee_current_balance / total_balance) * self.amount_interest
        #     interest_company = (profile.company_current_balance / total_balance) * self.amount_interest
        #     eligible_amount = self._get_eligible_amount(loan_lines=loan_lines, profile=profile) if loan_lines else False
        #     loaned_interest = ((eligible_amount / total_balance) * self.amount_interest) / 2 if eligible_amount and eligible_amount > 0 else False
        #     disburse_lines.append((0, 0, {
        #         'employee_id': profile.employee_id.id,
        #         'pf_profile_id': profile.id,
        #         'balance_opening': profile.balance_current,
        #         'interest_emp': interest_emp if not loaned_interest else loaned_interest,
        #         'interest_company': interest_company if not loaned_interest else loaned_interest
        #     })) #, 'interest_disburse_line': disburse_lines


    # @staticmethod
    # def _get_eligible_amount(loan_lines, profile):
    #     if loan_lines:
    #         loan_opening_amount = loan_lines[-1].opening_balance
    #         loan_during_fiscal_period = 0
    #         for line in filter(lambda x: x.new_loan > 0, loan_lines):
    #             loan_during_fiscal_period += line.new_loan if len(loan_lines) > 1 else 0
    #         loan_closing = loan_lines[0].closing_balance
    #         average_loan = (loan_opening_amount + loan_during_fiscal_period + loan_closing) / 2
    #         eligible_amount = profile.balance_current - average_loan
    #         return eligible_amount

    # def _get_pf_data(self):
    #     fiscal_month_start = utility.config_value(field='fiscal_month_from')
    #     fiscal_month_end = utility.config_value(field='fiscal_month_to')
    #     profit_disbursement_policy = utility.config_value(field='profit_disbursement_policy')
    #
    #     fiscal_year_start = fiscal_year_end = self.year
    #     if fiscal_month_start > fiscal_month_end:
    #         fiscal_year_start = fiscal_year_start - 1
    #     month_range = calendar.monthrange(fiscal_year_end, int(fiscal_month_end))
    #     fiscal_date_start = date(year=fiscal_year_start, month=int(fiscal_month_start), day=1)
    #     fiscal_date_end = date(year=fiscal_year_end, month=int(fiscal_month_end), day=int(month_range[1]))
    #     loan_query = [('date_installment', '>=', fiscal_date_start), ('date_installment', '<=', fiscal_date_end)]
    #     profile_query = [('pf_board_id', '=', self.pf_board_id.id), ('is_active', '=', True), ('membership_date', '<=', self.date_to)]
    #
    #     if profit_disbursement_policy == 'only_interested':
    #         profile_query = profile_query + [('is_interest_free', '=', False)]
    #
    #     pf_profiles = self.env['pf.profile'].search(profile_query)
    #     PFLoanLines = None #self.env['bs.pf.loan.installment.line'].search(loan_query, order='create_date desc')
    #     return pf_profiles, PFLoanLines, profit_disbursement_policy

    def action_draft(self):
        self.state = 'draft'


    def unlink(self):
        for record in self:
            if record.state != "draft":
                raise UserError("You can delete only draft data.")
            super(PFInterestDisburse, record).unlink()

    def get_contribution(self):
        self.get_contribution_monthly()
        self.env.cr.commit()
        self.get_contribution_yearly()
        return True

    def get_contribution_monthly(self):
        self.is_profit_distribution = False

        #--------------------
        from_year_month = self.date_from.strftime('%Y-%m')
        to_year_month = self.date_to.strftime('%Y-%m')
        monthly_line_obj = self.env['pf.interest.disburse.line.monthly']
        yearly_line_obj = self.env['pf.interest.disburse.line.yearly']
        #month_count = self.month_count

        #delete existing for new create
        monthly_line_obj.sudo().search([('pf_interest_id', '=', self.id)]).unlink()
        # delete existing for new create
        yearly_line_obj.sudo().search([('pf_interest_id', '=', self.id)]).unlink()

        #----------
        data_sql = """
                    SELECT tbl1.employee_id, tbl1.year, tbl1.month,
                        COALESCE(tbl2.op_pf_amt, 0) AS op_pf_amt, tbl1.pf_amt AS pf_amt,
                        COALESCE(tbl2.op_cpf_amt, 0) AS op_cpf_amt, tbl1.cpf_amt AS cpf_amt,
                        COALESCE(tbl2.op_loan_pf, 0) AS op_loan_pf, tbl1.loan_pf AS loan_pf,
                        COALESCE(tbl2.op_loan_cpf, 0) AS op_loan_cpf, tbl1.loan_cpf AS loan_cpf
                    FROM(
                        SELECT employee_id, year, month, SUM(pf_amount) as pf_amt, SUM(cpf_amount) as cpf_amt, 0 as loan_pf, 0 as loan_cpf from hr_employee_pf
                        WHERE CONCAT(year,'-',month) BETWEEN '{0}' and '{1}'
                        GROUP BY employee_id, year, month
                        ORDER BY employee_id, year, month
                    ) tbl1
                    LEFT JOIN (
                        SELECT employee_id, SUM(pf_amount) as op_pf_amt, SUM(cpf_amount) as op_cpf_amt, 0 as op_loan_pf, 0 as op_loan_cpf  from hr_employee_pf
                        WHERE CONCAT(year,'-',month) < '{0}'
                        GROUP BY employee_id
                        ORDER BY employee_id
                    ) tbl2 ON tbl1.employee_id=tbl2.employee_id
                    ORDER BY tbl1.employee_id, tbl1.year, tbl1.month;
                """.format(from_year_month, to_year_month)

        self.env.cr.execute(data_sql)
        query_res = self.env.cr.dictfetchall()

        prev_emp = ''
        for res in query_res:
            employee_id = res['employee_id']

            if employee_id != prev_emp:
                prev_emp = employee_id
                op_pf_amt = res['op_pf_amt']
                op_cpf_amt = res['op_cpf_amt']
                op_loan_pf = res['op_loan_pf']
                op_loan_cpf = res['op_loan_cpf']
                dur_pf_amt = 0
                dur_cpf_amt = 0
                dur_loan_pf = 0
                dur_loan_cpf = 0
            else:
                op_pf_amt += dur_pf_amt
                op_cpf_amt += dur_cpf_amt
                op_loan_pf += dur_loan_pf
                op_loan_cpf += dur_loan_cpf

            dur_pf_amt = res['pf_amt']
            dur_cpf_amt = res['cpf_amt']
            dur_loan_pf = res['loan_pf']
            dur_loan_cpf = res['loan_cpf']

            create_vals = {
                'pf_interest_id': self.id,
                'employee_id': employee_id,
                'year': res['year'],
                'month': res['month'],

                'op_pf_amt': op_pf_amt,
                'pf_amt': dur_pf_amt,
                'op_cpf_amt': op_cpf_amt,
                'cpf_amt': dur_cpf_amt,
                'op_loan_amt_pf': op_loan_pf,
                'loan_amt_pf': dur_loan_pf,
                'op_loan_amt_cpf': op_loan_cpf,
                'loan_amt_cpf': dur_loan_cpf
            }
            monthly_line_obj.sudo().create(create_vals)

        return True

    def get_contribution_yearly(self):
        self.is_profit_distribution = False

        # --------------------
        yearly_line_obj = self.env['pf.interest.disburse.line.yearly']
        month_count = self.month_count

        # delete existing for new create
        yearly_line_obj.sudo().search([('pf_interest_id', '=', self.id)]).unlink()

        # ----------------- Yearly contribution
        data_sql2 = """
                SELECT employee_id,
                    SUM(balance_net_pf_amt)/{0} as avg_pf,
                    SUM(balance_net_cpf_amt)/{0} as avg_cpf
                FROM pf_interest_disburse_line_monthly
                WHERE pf_interest_id = {1}
                GROUP BY employee_id
                ORDER BY employee_id
            """.format(month_count, self.id)

        self.env.cr.execute(data_sql2)
        query_res2 = self.env.cr.dictfetchall()

        for res in query_res2:
            employee_id = res['employee_id']

            create_vals2 = {
                'pf_interest_id': self.id,
                'employee_id': employee_id,
                'balance_net_pf_amt': round(res['avg_pf'], 2),
                'balance_net_cpf_amt': round(res['avg_cpf'], 2)
            }
            yearly_line_obj.sudo().create(create_vals2)

        return True

    def set_profit_distribution(self):
        #self.get_contribution_yearly()
        self.is_profit_distribution = True
        for rec in self:
            amount_interest = rec.amount_interest
            total_contribution = rec.total_contribution
            unit_interest = amount_interest/total_contribution

            for line in rec.interest_disburse_line_yearly:
                net_pf_amt = line.balance_net_pf_amt
                net_cpf_amt = line.balance_net_cpf_amt

                line.interest_pf = round(unit_interest * net_pf_amt, 2)
                line.interest_cpf = round(unit_interest * net_cpf_amt, 2)

        return True

class PFInterestDisburseLineMonthly(models.Model):
    _name = "pf.interest.disburse.line.monthly"
    _description = "pf.interest.disburse.line.monthly"

    pf_interest_id = fields.Many2one(comodel_name='pf.interest.disburse', string='Monthly PF Profit Disburse', ondelete='cascade')

    employee_id = fields.Many2one(comodel_name='hr.employee', string='Employee', required=True)
    pf_profile_id = fields.Many2one(comodel_name='pf.profile', string='PF Profile')
    year = fields.Char(string='Year', required=True)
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
    ], string='Month', required=True)

    op_pf_amt = fields.Float(string='Opening PF', default=0.0)
    pf_amt = fields.Float(string='During PF', default=0.0)
    op_cpf_amt = fields.Float(string='Opening CPF', default=0.0)
    cpf_amt = fields.Float(string='During CPF', default=0.0)
    op_loan_amt_pf = fields.Float(string='Opening Loan (PF)', default=0.0)
    loan_amt_pf = fields.Float(string='During Loan (PF)', default=0.0)
    op_loan_amt_cpf = fields.Float(string='Opening Loan (CPF)', default=0.0)
    loan_amt_cpf = fields.Float(string='During Loan (CPF)', default=0.0)

    #------------ Net contribution
    opening_net_pf_amt = fields.Float(string='Net Opening PF', default=0.0)
    opening_net_cpf_amt = fields.Float(string='Net Opening CPF', default=0.0)
    opening_total_contribution = fields.Float(string='Net Opening Contribution', default=0.0)

    net_pf_amt = fields.Float(string='Net During PF', default=0.0)
    net_cpf_amt = fields.Float(string='Net During CPF', default=0.0)
    total_contribution = fields.Float(string='Net During Contribution', default=0.0)

    balance_net_pf_amt = fields.Float(string='Net Balance PF ', default=0.0, compute="get_net_contribution",
                                      store=True)
    balance_net_cpf_amt = fields.Float(string='Net Balance CPF', default=0.0, compute="get_net_contribution",
                                      store=True)
    balance_total_contribution = fields.Float(string='Net Balance Contribution', default=0.0, compute="get_net_contribution",
                                      store=True)

    #-----------------
    interest_pf = fields.Float(string='Profit PF', default=0.0)
    interest_cpf = fields.Float(string='Profit CPF', default=0.0)
    interest_total = fields.Float(string='Total Profit', default=0.0, compute="get_total_interest", store=True)

    @api.depends('op_pf_amt', 'pf_amt', 'op_cpf_amt', 'cpf_amt', 'op_loan_amt_pf', 'loan_amt_pf', 'op_loan_amt_cpf', 'loan_amt_cpf')
    def get_net_contribution(self):
        for rec in self:
            rec.opening_net_pf_amt = round(rec.op_pf_amt - rec.op_loan_amt_pf, 2)
            rec.opening_net_cpf_amt = round(rec.op_cpf_amt - rec.op_loan_amt_cpf, 2)
            rec.opening_total_contribution = round(rec.opening_net_pf_amt + rec.opening_net_cpf_amt, 2)

            rec.net_pf_amt = round(rec.pf_amt - rec.loan_amt_pf, 2)
            rec.net_cpf_amt = round(rec.cpf_amt - rec.loan_amt_cpf, 2)
            rec.total_contribution = round(rec.net_pf_amt + rec.net_cpf_amt, 2)

            rec.balance_net_pf_amt = round(rec.opening_net_pf_amt + rec.net_pf_amt, 2)
            rec.balance_net_cpf_amt = round(rec.opening_net_cpf_amt + rec.net_cpf_amt, 2)
            rec.balance_total_contribution = round(rec.balance_net_pf_amt + rec.balance_net_cpf_amt, 2)

    @api.depends('interest_pf', 'interest_cpf')
    def get_total_interest(self):
        for rec in self:
            rec.interest_total = round(rec.interest_pf + rec.interest_cpf, 2)

class PFInterestDisburseLineYearly(models.Model):
    _name = "pf.interest.disburse.line.yearly"
    _description = "pf.interest.disburse.line.yearly"

    pf_interest_id = fields.Many2one(comodel_name='pf.interest.disburse', string='Yearly PF Profit Disburse', ondelete='cascade')

    employee_id = fields.Many2one(comodel_name='hr.employee', string='Employee', required=True)
    pf_profile_id = fields.Many2one(comodel_name='pf.profile', string='PF Profile')

    #------------ Net contribution
    balance_net_pf_amt = fields.Float(string='PF Contribution', default=0.0)
    balance_net_cpf_amt = fields.Float(string='CPF Contribution', default=0.0)
    balance_total_contribution = fields.Float(string='Total Contribution', default=0.0, compute="get_net_contribution_yearly",
                                      store=True)

    #-----------------
    interest_pf = fields.Float(string='Profit PF', default=0.0)
    interest_cpf = fields.Float(string='Profit CPF', default=0.0)
    interest_total = fields.Float(string='Total Profit', default=0.0, compute="get_total_interest_yearly", store=True)

    @api.depends('balance_net_pf_amt', 'balance_net_cpf_amt')
    def get_net_contribution_yearly(self):
        for rec in self:
            rec.balance_total_contribution = round(rec.balance_net_pf_amt + rec.balance_net_cpf_amt, 2)

    @api.depends('interest_pf', 'interest_cpf')
    def get_total_interest_yearly(self):
        for rec in self:
            rec.interest_total = round(rec.interest_pf + rec.interest_cpf, 2)

class PFInterestDisburseLine(models.Model):
    _name = "pf.interest.disburse.line"
    _description = "pf.interest.disburse.line"

    pf_interest_id = fields.Many2one(comodel_name='pf.interest.disburse', string='PF Profit Disburse', ondelete='cascade')

    employee_id = fields.Many2one(comodel_name='hr.employee', string='Employee', required=True)
    pf_profile_id = fields.Many2one(comodel_name='pf.profile', string='PF Profile', required=True)
    balance_opening = fields.Float(string='Opening Balance', required=True)
    interest_emp = fields.Float(string='Employee Profit')
    interest_company = fields.Float(string='Company Profit')

    #
    # @api.depends('pf_profile_id', 'interest_emp', 'interest_company')
    # def _compute_cur_balance(self):
    #     for rec in self:
    #         if rec.pf_profile_id and rec.interest_emp and rec.interest_company:
    #             rec.balance_current = rec.pf_profile_id.balance_current + rec.interest_company + rec.interest_emp
    #             rec.pf_profile_id.balance_current = rec.balance_current
    #             # TODO update current balance

    #
    # @api.onchange('pf_profile_id', 'interest_emp', 'interest_company')
    # def onchange_contributions(self):
    #     if self.contribution_employee and self.contribution_company and self.pf_profile_id:
    #         self.pf_profile_id.write({
    #             'employee_current_balance': self.pf_profile_id.employee_current_balance + self.interest_emp,
    #             'company_current_balance': self.pf_profile_id.company_current_balance + self.interest_company,
    #         })

