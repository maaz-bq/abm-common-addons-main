from odoo import fields, models, _, api
from odoo.exceptions import ValidationError
from num2words import num2words
import datetime

from datetime import datetime, timedelta
import calendar
from dateutil.relativedelta import relativedelta

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class CustomerLedgerReport(models.TransientModel):
    _name = "customer.ledger.report.wizard"
    _description = "Customer Ledger"

    ledger_file_data = fields.Binary('Customer Ledger Report')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    customer_reference_id = fields.Many2one('res.users', string='Customer Reference')
    partner_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('special', 'Special Discount'),
    ], string='Customer Type')
    partner_id = fields.Many2one('res.partner', string='Customer',
                                 domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    balance_type = fields.Selection([
        ('receivable', 'Receivable'),
        ('advance', 'Advance'),
        ('adv_recv', 'Receivable with Advance'),
    ], string='Balance Type', default='receivable')

    advance_account_ids = fields.Many2many(comodel_name='account.account',
                                           relation='adv_acc_cus_ledger_rel',
                                           column1='cus_ledger_col',
                                           column2='adv_acc_id_col', string="Advance Accounts",
                                           domain="[('user_type_id.type', '=', 'payable'), ('is_cus_adv_ledger', '=', True)]")
    receive_account_ids = fields.Many2many(comodel_name='account.account',
                                           relation='recv_acc_cus_ledger_rel',
                                           column1='cus_ledger_col',
                                           column2='recv_acc_id_col', string="Receivable Accounts",
                                           domain="[('user_type_id.type', '=', 'receivable'), ('is_cus_rec_ledger', '=', True)]")
    include_zero_balance = fields.Boolean(string='Include Zero Balance')

    @api.onchange('partner_type')
    def _onchange_partner_type(self):
        partner_domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
        if self.partner_type:
            partner_domain = partner_domain + [('mobile_customer_type', '=', self.partner_type)]
        return {'domain': {
            'partner_id': partner_domain,
        }}

    @api.onchange('date_range', 'financial_year')
    def onchange_date_range(self):
        if self.date_range:
            date = datetime.today()
            if self.date_range == 'today':
                self.start_date = date.strftime("%Y-%m-%d")
                self.end_date = date.strftime("%Y-%m-%d")
            if self.date_range == 'this_week':
                day_today = date - timedelta(days=date.weekday())
                self.start_date = (day_today - timedelta(days=date.weekday())).strftime("%Y-%m-%d")
                self.end_date = (day_today + timedelta(days=6)).strftime("%Y-%m-%d")
            if self.date_range == 'this_month':
                self.start_date = datetime(date.year, date.month, 1).strftime("%Y-%m-%d")
                self.end_date = datetime(date.year, date.month, calendar.mdays[date.month]).strftime("%Y-%m-%d")
            if self.date_range == 'this_quarter':
                if int((date.month - 1) / 3) == 0:  # First quarter
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 3, calendar.mdays[3]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 1:  # Second quarter
                    self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 6, calendar.mdays[6]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 2:  # Third quarter
                    self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 9, calendar.mdays[9]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 3:  # Fourth quarter
                    self.start_date = datetime(date.year, 10, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, calendar.mdays[12]).strftime("%Y-%m-%d")
            if self.date_range == 'this_financial_year':
                if self.financial_year == 'january_december':
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'april_march':
                    if date.month < 4:
                        self.start_date = datetime(date.year - 1, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 3, 31).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 3, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'july_june':
                    if date.month < 7:
                        self.start_date = datetime(date.year - 1, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 6, 30).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 6, 30).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(days=1))
            if self.date_range == 'yesterday':
                self.start_date = date.strftime("%Y-%m-%d")
                self.end_date = date.strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(days=7))
            if self.date_range == 'last_week':
                day_today = date - timedelta(days=date.weekday())
                self.start_date = (day_today - timedelta(days=date.weekday())).strftime("%Y-%m-%d")
                self.end_date = (day_today + timedelta(days=6)).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(months=1))
            if self.date_range == 'last_month':
                self.start_date = datetime(date.year, date.month, 1).strftime("%Y-%m-%d")
                self.end_date = datetime(date.year, date.month, calendar.mdays[date.month]).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(months=3))
            if self.date_range == 'last_quarter':
                if int((date.month - 1) / 3) == 0:  # First quarter
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 3, calendar.mdays[3]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 1:  # Second quarter
                    self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 6, calendar.mdays[6]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 2:  # Third quarter
                    self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 9, calendar.mdays[9]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 3:  # Fourth quarter
                    self.start_date = datetime(date.year, 10, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, calendar.mdays[12]).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(years=1))
            if self.date_range == 'last_financial_year':
                if self.financial_year == 'january_december':
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'april_march':
                    if date.month < 4:
                        self.start_date = datetime(date.year - 1, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 3, 31).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 3, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'july_june':
                    if date.month < 7:
                        self.start_date = datetime(date.year - 1, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 6, 30).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 6, 30).strftime("%Y-%m-%d")

    @api.model
    def _get_default_date_range(self):
        return self.env.user.company_id.date_range

    @api.model
    def _get_default_financial_year(self):
        return self.env.user.company_id.financial_year

    financial_year = fields.Selection(
        [('april_march', '1 April to 31 March'),
         ('july_june', '1 july to 30 June'),
         ('january_december', '1 Jan to 31 Dec')],
        string='Financial Year', default=_get_default_financial_year)

    date_range = fields.Selection(
        [('today', 'Today'),
         ('this_week', 'This Week'),
         ('this_month', 'This Month'),
         ('this_quarter', 'This Quarter'),
         ('this_financial_year', 'This financial Year'),
         ('yesterday', 'Yesterday'),
         ('last_week', 'Last Week'),
         ('last_month', 'Last Month'),
         ('last_quarter', 'Last Quarter'),
         ('last_financial_year', 'Last Financial Year')],
        string='Date Range', default=_get_default_date_range
    )

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def amount_in_words(self, amount):
        amount_in_words = "".join(num2words(amount, lang='en_IN').title().replace("-", " ")).replace(",",
                                                                                                     "") + " Taka Only"
        return amount_in_words

    @api.onchange('customer_reference_id')
    def _onchange_customer_reference_id(self):
        if self.customer_reference_id:
            return {'domain': {'partner_id': [('reference_id', '=', self.customer_reference_id.id)]}}
        else:
            return {'domain': {'partner_id': []}}

    @api.onchange('partner_id', 'balance_type')
    def _onchange_account_ids(self):
        partner_id = self.partner_id
        if self.balance_type:
            if partner_id:
                return {'value': {'advance_account_ids': partner_id.customer_advance_account_id,
                                  'receive_account_ids': partner_id.property_account_receivable_id}}
            else:
                return {'value': {'advance_account_ids': None,
                                  'receive_account_ids': None}}
        else:
            return {'value': {'advance_account_ids': None,
                              'receive_account_ids': None}}

    def customer_ledger_excel(self):
        start_date = datetime.strptime(str(self.start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(self.end_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        partner_id = self.partner_id.id
        customer_reference_id = self.customer_reference_id.id
        balance_type = self.balance_type
        adv_acc_ids = tuple(self.advance_account_ids.ids)
        recv_acc_ids = tuple(self.receive_account_ids.ids)

        file_name = "Customer Ledger Report (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()
        ledger_data = self.customer_ledger_sql(start_date, end_date, partner_id, customer_reference_id, balance_type, adv_acc_ids,
                                               recv_acc_ids)
        main_data = ledger_data['csr']

        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('left')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'right'})
        format3.set_border()
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format5.set_align('right')
        format5.set_border()

        sheet = workbook.add_worksheet('Customer Ledger Report')

        balance_type = ledger_data['form']['balance_type']
        include_zero_balance = ledger_data['form']['include_zero_balance']

        if balance_type in ('advance', 'receivable'):
            sheet.merge_range(0, 0, 1, 5, 'Customer Ledger Report (%s - %s)' % (start_date, end_date), format0)
            sheet.write(2, 0, 'Customer', format1)
            sheet.write(2, 1, 'Reference', format1)
            sheet.write(2, 2, 'Opening', format1)
            sheet.write(2, 3, 'Debit', format1)
            sheet.write(2, 4, 'Credit', format1)
            sheet.write(2, 5, 'Balance', format1)
        else:
            sheet.merge_range(0, 0, 1, 11, 'Customer Ledger Report (%s - %s)' % (start_date, end_date), format0)
            sheet.write(2, 0, 'Customer', format1)
            sheet.write(2, 1, 'Reference', format1)
            sheet.write(2, 2, 'Opening', format1)
            sheet.write(2, 3, 'Debit', format1)
            sheet.write(2, 4, 'Credit', format1)
            sheet.write(2, 5, 'Advance', format1)
            sheet.write(2, 6, 'Balance', format1)
            sheet.write(2, 7, 'Total Collection', format1)
            sheet.write(2, 8, 'Cash Amount', format1)
            sheet.write(2, 9, 'Bank Amount', format1)
            sheet.write(2, 10, 'Provision/Discount', format1)
            sheet.write(2, 11, 'Credit Note', format1)

        balance = 0
        provision = 0
        total_op = 0
        total_debit = 0
        total_credit = 0
        total_adv = 0
        total_balance = 0
        total_net_credit = 0
        total_cash_amt = 0
        total_bank_amt = 0
        total_provision_amt = 0
        total_net_ret_amt = 0

        row = 3
        col = 0

        if balance_type in ('advance'):
            # Advance Report(non - zero balance)
            if not include_zero_balance:
                for rec in main_data:
                    balance = rec['op_bl'] + (rec['debit'] - rec['credit'])

                    if balance < 0:
                        sheet.write(row, col, rec['partner_name'], format2)
                        col = col + 1
                        sheet.write(row, col, rec['ref_name'], format2)
                        col = col + 1
                        if rec['op_bl'] != 0:
                            sheet.write(row, col, round(rec['op_bl'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_op = total_op + rec['op_bl']
                        col = col + 1
                        if rec['debit'] != 0:
                            sheet.write(row, col, round(rec['debit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_debit = total_debit + rec['debit']
                        col = col + 1
                        if rec['credit'] != 0:
                            sheet.write(row, col, round(rec['credit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_credit = total_credit + rec['credit']
                        col = col + 1
                        sheet.write(row, col, round(balance, 2), format3)
                        total_balance = total_balance + balance

                        row = row + 1
                        col = 0

            # Advance Report(zero balance)
            else:
                for rec in main_data:
                    balance = rec['op_bl'] + (rec['debit'] - rec['credit'])

                    if balance < 0 or balance == 0:
                        sheet.write(row, col, rec['partner_name'], format2)
                        col = col + 1
                        sheet.write(row, col, rec['ref_name'], format2)
                        col = col + 1
                        if rec['op_bl'] != 0:
                            sheet.write(row, col, round(rec['op_bl'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_op = total_op + rec['op_bl']
                        col = col + 1
                        if rec['debit'] != 0:
                            sheet.write(row, col, round(rec['debit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_debit = total_debit + rec['debit']
                        col = col + 1
                        if rec['credit'] != 0:
                            sheet.write(row, col, round(rec['credit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_credit = total_credit + rec['credit']
                        col = col + 1
                        sheet.write(row, col, round(balance, 2), format3)
                        total_balance = total_balance + balance

                        row = row + 1
                        col = 0

        elif balance_type in ('receivable'):
            # Receivable Report(non - zero balance)
            if not include_zero_balance:
                for rec in main_data:
                    balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])

                    if balance > 0:
                        sheet.write(row, col, rec['partner_name'], format2)
                        col = col + 1
                        sheet.write(row, col, rec['ref_name'], format2)
                        col = col + 1
                        if rec['op_bl'] != 0:
                            sheet.write(row, col, round(rec['op_bl'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_op = total_op + rec['op_bl']
                        col = col + 1
                        if rec['debit'] != 0:
                            sheet.write(row, col, round(rec['debit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_debit = total_debit + rec['debit']
                        col = col + 1
                        if rec['credit'] != 0:
                            sheet.write(row, col, round(rec['credit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_credit = total_credit + rec['credit']
                        col = col + 1
                        sheet.write(row, col, round(balance, 2), format3)
                        total_balance = total_balance + balance

                        row = row + 1
                        col = 0

            # Receivable Report(zero balance)
            else:
                for rec in main_data:
                    balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])

                    if balance > 0 or balance == 0:
                        sheet.write(row, col, rec['partner_name'], format2)
                        col = col + 1
                        sheet.write(row, col, rec['ref_name'], format2)
                        col = col + 1
                        if rec['op_bl'] != 0:
                            sheet.write(row, col, round(rec['op_bl'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_op = total_op + rec['op_bl']
                        col = col + 1
                        if rec['debit'] != 0:
                            sheet.write(row, col, round(rec['debit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_debit = total_debit + rec['debit']
                        col = col + 1
                        if rec['credit'] != 0:
                            sheet.write(row, col, round(rec['credit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_credit = total_credit + rec['credit']
                        col = col + 1
                        sheet.write(row, col, round(balance, 2), format3)
                        total_balance = total_balance + balance

                        row = row + 1
                        col = 0

        else:
            # Receivable with Advance Report (non-zero balance)
            if not include_zero_balance:
                for rec in main_data:
                    balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])

                    if balance != 0:
                        sheet.write(row, col, rec['partner_name'], format2)
                        col = col + 1
                        sheet.write(row, col, rec['ref_name'], format2)
                        col = col + 1
                        if rec['op_bl'] != 0:
                            sheet.write(row, col, round(rec['op_bl'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_op = total_op + rec['op_bl']
                        col = col + 1
                        if rec['debit'] != 0:
                            sheet.write(row, col, round(rec['debit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_debit = total_debit + rec['debit']
                        col = col + 1
                        if rec['credit'] != 0:
                            sheet.write(row, col, round(rec['credit'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_credit = total_credit + rec['credit']
                        col = col + 1
                        if rec['adv_bl'] != 0:
                            sheet.write(row, col, round(rec['adv_bl'], 2), format3)
                        else:
                            sheet.write(row, col, None, format3)
                        total_adv = total_adv + rec['adv_bl']
                        col = col + 1
                        sheet.write(row, col, round(balance, 2), format3)
                        total_balance = total_balance + balance
                        col = col + 1
                        sheet.write(row, col, round(rec['net_credit'], 2), format3)
                        total_net_credit = total_net_credit + rec['net_credit']
                        col = col + 1
                        sheet.write(row, col, round(rec['cash_amt'], 2), format3)
                        total_cash_amt = total_cash_amt + rec['cash_amt']
                        col = col + 1
                        sheet.write(row, col, round(rec['bank_amt'], 2), format3)
                        total_bank_amt = total_bank_amt + rec['bank_amt']

                        provision = rec['credit'] - (rec['cash_amt'] + rec['bank_amt'] + rec['net_ret_amt'])
                        col = col + 1
                        sheet.write(row, col, round(provision, 2), format3)
                        total_provision_amt = total_provision_amt + provision
                        col = col + 1
                        sheet.write(row, col, round(rec['net_ret_amt'], 2), format3)
                        total_net_ret_amt = total_net_ret_amt + rec['net_ret_amt']

                        row = row + 1
                        col = 0

            # Receivable with Advance Report (zero balance)
            else:
                for rec in main_data:
                    balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])

                    sheet.write(row, col, rec['partner_name'], format2)
                    col = col + 1
                    sheet.write(row, col, rec['ref_name'], format2)
                    col = col + 1
                    if rec['op_bl'] != 0:
                        sheet.write(row, col, round(rec['op_bl'], 2), format3)
                    else:
                        sheet.write(row, col, None, format3)
                    total_op = total_op + rec['op_bl']
                    col = col + 1
                    if rec['debit'] != 0:
                        sheet.write(row, col, round(rec['debit'], 2), format3)
                    else:
                        sheet.write(row, col, None, format3)
                    total_debit = total_debit + rec['debit']
                    col = col + 1
                    if rec['credit'] != 0:
                        sheet.write(row, col, round(rec['credit'], 2), format3)
                    else:
                        sheet.write(row, col, None, format3)
                    total_credit = total_credit + rec['credit']
                    col = col + 1
                    if rec['adv_bl'] != 0:
                        sheet.write(row, col, round(rec['adv_bl'], 2), format3)
                    else:
                        sheet.write(row, col, None, format3)
                    total_adv = total_adv + rec['adv_bl']
                    col = col + 1
                    sheet.write(row, col, round(balance, 2), format3)
                    total_balance = total_balance + balance
                    col = col + 1
                    sheet.write(row, col, round(rec['net_credit'], 2), format3)
                    total_net_credit = total_net_credit + rec['net_credit']
                    col = col + 1
                    sheet.write(row, col, round(rec['cash_amt'], 2), format3)
                    total_cash_amt = total_cash_amt + rec['cash_amt']
                    col = col + 1
                    sheet.write(row, col, round(rec['bank_amt'], 2), format3)
                    total_bank_amt = total_bank_amt + rec['bank_amt']

                    provision = rec['credit'] - (rec['cash_amt'] + rec['bank_amt'] + rec['net_ret_amt'])
                    col = col + 1
                    sheet.write(row, col, round(provision, 2), format3)
                    total_provision_amt = total_provision_amt + provision
                    col = col + 1
                    sheet.write(row, col, round(rec['net_ret_amt'], 2), format3)
                    total_net_ret_amt = total_net_ret_amt + rec['net_ret_amt']

                    row = row + 1
                    col = 0

        # for rec in main_data:
        #
        #     if balance_type in ('advance'):
        #         balance = rec['op_bl'] + (rec['debit'] - rec['credit'])
        #     else:
        #         balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])
        #
        #     sheet.write(row, col, rec['partner_name'], format2)
        #
        #     if balance_type == 'receivable' and balance > 0:
        #
        #         if rec['op_bl'] != 0:
        #             sheet.write(row, col + 1, round(rec['op_bl'], 2), format3)
        #         else:
        #             sheet.write(row, col + 1, None, format3)
        #         total_op = total_op + rec['op_bl']
        #
        #         if rec['debit'] != 0:
        #             sheet.write(row, col + 2, round(rec['debit'], 2), format3)
        #         else:
        #             sheet.write(row, col + 2, None, format3)
        #         total_debit = total_debit + rec['debit']
        #
        #         if rec['credit'] != 0:
        #             sheet.write(row, col + 3, round(rec['credit'], 2), format3)
        #         else:
        #             sheet.write(row, col + 3, None, format3)
        #         total_credit = total_credit + rec['credit']
        #
        #         sheet.write(row, col + 4, round(balance, 2), format3)
        #         total_balance = total_balance + balance
        #
        #         row = row + 1
        #
        #     elif balance_type == 'advance' and balance < 0:
        #         if rec['op_bl'] != 0:
        #             sheet.write(row, col + 1, round(rec['op_bl'], 2), format3)
        #         else:
        #             sheet.write(row, col + 1, None, format3)
        #         total_op = total_op + rec['op_bl']
        #
        #         if rec['debit'] != 0:
        #             sheet.write(row, col + 2, round(rec['debit'], 2), format3)
        #         else:
        #             sheet.write(row, col + 2, None, format3)
        #         total_debit = total_debit + rec['debit']
        #
        #         if rec['credit'] != 0:
        #             sheet.write(row, col + 3, round(rec['credit'], 2), format3)
        #         else:
        #             sheet.write(row, col + 3, None, format3)
        #         total_credit = total_credit + rec['credit']
        #
        #         sheet.write(row, col + 4, round(balance, 2), format3)
        #         total_balance = total_balance + balance
        #
        #         row = row + 1
        #
        #     elif balance_type == 'adv_recv' and balance != 0:
        #         if rec['op_bl'] != 0:
        #             sheet.write(row, col + 1, round(rec['op_bl'], 2), format3)
        #         else:
        #             sheet.write(row, col + 1, None, format3)
        #         total_op = total_op + rec['op_bl']
        #
        #         if rec['debit'] != 0:
        #             sheet.write(row, col + 2, round(rec['debit'], 2), format3)
        #         else:
        #             sheet.write(row, col + 2, None, format3)
        #         total_debit = total_debit + rec['debit']
        #
        #         if rec['credit'] != 0:
        #             sheet.write(row, col + 3, round(rec['credit'], 2), format3)
        #         else:
        #             sheet.write(row, col + 3, None, format3)
        #         total_credit = total_credit + rec['credit']
        #
        #         if rec['adv_bl'] != 0:
        #             sheet.write(row, col + 4, round(rec['adv_bl'], 2), format3)
        #         else:
        #             sheet.write(row, col + 4, None, format3)
        #         total_adv = total_adv + rec['adv_bl']
        #
        #         sheet.write(row, col + 5, round(balance, 2), format3)
        #
        #         sheet.write(row, col + 6, round(rec['net_credit'], 2), format3)
        #         total_net_credit = total_net_credit + rec['net_credit']
        #
        #         sheet.write(row, col + 7, round(rec['cash_amt'], 2), format3)
        #         total_cash_amt = total_cash_amt + rec['cash_amt']
        #
        #         sheet.write(row, col + 8, round(rec['bank_amt'], 2), format3)
        #         total_bank_amt = total_bank_amt + rec['bank_amt']
        #
        #         provision = rec['credit'] - (rec['cash_amt'] + rec['bank_amt'] + rec['net_ret_amt'])
        #
        #         sheet.write(row, col + 9, round(provision, 2), format3)
        #         total_provision_amt = total_provision_amt + provision
        #
        #         sheet.write(row, col + 10, round(rec['net_ret_amt'], 2), format3)
        #         total_net_ret_amt = total_net_ret_amt + rec['net_ret_amt']
        #
        #         row = row + 1

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format5)
        sheet.write(final_row, final_col + 2, round(total_op, 2), format5)
        sheet.write(final_row, final_col + 3, round(total_debit, 2), format5)
        sheet.write(final_row, final_col + 4, round(total_credit, 2), format5)

        if balance_type == 'adv_recv':
            sheet.write(final_row, final_col + 5, round(total_adv, 2), format5)

            sheet.write(final_row, final_col + 6, round(total_balance, 2), format5)

            sheet.write(final_row, final_col + 7, round(total_net_credit, 2), format5)

            sheet.write(final_row, final_col + 8, round(total_cash_amt, 2), format5)

            sheet.write(final_row, final_col + 9, round(total_bank_amt, 2), format5)

            sheet.write(final_row, final_col + 10, round(total_provision_amt, 2), format5)

            sheet.write(final_row, final_col + 11, round(total_net_ret_amt, 2), format5)
        else:
            sheet.write(final_row, final_col + 5, round(total_balance, 2), format5)

        # workbook.save(file_name)
        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'ledger_file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Customer Ledger Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=customer.ledger.report.wizard&field=ledger_file_data&id=%s&filename=%s' % (
            self.id, file_name),
            'target': 'self',
        }

    def customer_ledger_html(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id.id
        customer_reference_id = self.customer_reference_id.id
        balance_type = self.balance_type
        adv_acc_ids = self.advance_account_ids.ids
        recv_acc_ids = self.receive_account_ids.ids

        # get data from sql
        data = self.customer_ledger_sql(start_date, end_date, partner_id, customer_reference_id, balance_type, adv_acc_ids, recv_acc_ids)

        if balance_type in ('advance', 'receivable'):
            return self.env.ref(
                'custom_sale.customer_ledger_report_tmpl_html').with_context(landscape=False).report_action(self,
                                                                                                            data=data)
        else:
            return self.env.ref(
                'custom_sale.customer_ledger_report_tmpl_html').with_context(landscape=True).report_action(self,
                                                                                                           data=data)

    def customer_ledger_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id.id
        customer_reference_id = self.customer_reference_id.id
        balance_type = self.balance_type
        adv_acc_ids = tuple(self.advance_account_ids.ids)
        recv_acc_ids = tuple(self.receive_account_ids.ids)

        # get data from sql
        data = self.customer_ledger_sql(start_date, end_date, partner_id, customer_reference_id, balance_type, adv_acc_ids, recv_acc_ids)

        if balance_type in ('advance', 'receivable'):
            return self.env.ref(
                'custom_sale.customer_ledger_report_tmpl').with_context(landscape=False).report_action(self, data=data)
        else:
            return self.env.ref(
                'custom_sale.customer_ledger_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def customer_ledger_sql(self, start_date, end_date, partner_id, customer_reference_id, balance_type, adv_acc_ids, recv_acc_ids):
        # fromDateFilter = ""
        # if start_date:
        #     fromDateFilter = "%s" % start_date
        # else:
        #     fromDateFilter = "01-01-2000"

        adv_account_ids = tuple(self.env['account.account'].search(
            [('user_type_id.type', '=', 'payable'), ('is_cus_adv_ledger', '=', True)]).ids)
        recv_account_ids = tuple(self.env['account.account'].search(
            [('user_type_id.type', '=', 'receivable'), ('is_cus_rec_ledger', '=', True)]).ids)

        customerFilter = ""
        refFilter = ""
        adv_acc_filter = ""
        acc_filter = ""
        account_type_filter = ""

        if partner_id:
            customerFilter = "AND rp.id = %s" % partner_id
        if customer_reference_id:
            refFilter = "WHERE final_tbl.reference_id = %s" % customer_reference_id

        if len(adv_acc_ids) > 1:
            adv_acc_filter = "AND amvl.account_id IN {0}".format(adv_acc_ids)
        elif len(adv_acc_ids) == 1:
            adv_acc_filter = "AND amvl.account_id = %s" % adv_acc_ids[0]
        else:
            if len(adv_account_ids) > 1:
                adv_acc_filter = "AND amvl.account_id IN {0}".format(adv_account_ids)
            elif len(adv_account_ids) == 1:
                adv_acc_filter = "AND amvl.account_id = %s" % adv_account_ids[0]
            else:
                raise ValidationError(_('No advance account is mapped.'))

        if balance_type in ('receivable', 'adv_recv'):
            account_type_filter = "AND account_internal_type = 'receivable'"
            account_type_filter2 = "AND account_internal_type = 'payable'"

            if len(recv_acc_ids) > 1:
                acc_filter = "AND amvl.account_id IN {0}".format(recv_acc_ids)
            elif len(recv_acc_ids) == 1:
                acc_filter = "AND amvl.account_id = %s" % recv_acc_ids[0]
            else:
                if len(recv_account_ids) > 1:
                    acc_filter = "AND amvl.account_id IN {0}".format(recv_account_ids)
                elif len(recv_account_ids) == 1:
                    acc_filter = "AND amvl.account_id = %s" % recv_account_ids[0]
                else:
                    raise ValidationError(_('No receivable account is mapped.'))
        else:
            account_type_filter = "AND account_internal_type = 'payable'"
            account_type_filter2 = "AND account_internal_type = 'receivable'"

            if len(adv_acc_ids) > 1:
                acc_filter = "AND amvl.account_id IN {0}".format(adv_acc_ids)
            elif len(adv_acc_ids) == 1:
                acc_filter = "AND amvl.account_id = %s" % adv_acc_ids[0]
            else:
                if len(adv_account_ids) > 1:
                    acc_filter = "AND amvl.account_id IN {0}".format(adv_account_ids)
                elif len(adv_account_ids) == 1:
                    acc_filter = "AND amvl.account_id = %s" % adv_account_ids[0]
                else:
                    raise ValidationError(_('No payable account is mapped.'))

        data_sql = """
                    SELECT final_tbl.partner_id AS partner_id, final_tbl.partner_name AS partner_name, final_tbl.reference_id, rpr.name AS ref_name,
                    COALESCE(SUM(final_tbl.op_bl),0) AS op_bl, COALESCE(SUM(final_tbl.debit),0) AS debit, 
                    COALESCE(SUM(final_tbl.credit),0) AS credit, COALESCE(final_tbl.adv_bl, 0) AS adv_bl, 
                    COALESCE(SUM(final_tbl.credit - final_tbl.net_ret_amt), 0) AS net_credit, COALESCE(SUM(final_tbl.net_ret_amt), 0) AS net_ret_amt,
                    COALESCE(SUM(final_tbl.cash_amt), 0) AS cash_amt, COALESCE(SUM(final_tbl.bank_amt), 0) AS bank_amt
                    FROM (
                        SELECT tbl3.partner_id AS partner_id, tbl3.partner_name AS partner_name, tbl3.reference_id, COALESCE(SUM(tbl3.op_bl),0) AS op_bl, COALESCE(SUM(tbl3.debit),0) AS debit, COALESCE(SUM(tbl3.credit),0) AS credit, COALESCE(adv_tbl.adv_bl, 0) AS adv_bl, COALESCE(SUM(cr_tbl.net_ret_amt), 0) AS net_ret_amt, COALESCE(payment_tbl.cash_amt, 0) AS cash_amt, COALESCE(payment_tbl.bank_amt, 0) AS bank_amt
                        FROM(
                            SELECT partner_id, partner_name, reference_id, op_bl AS op_bl, 0 AS debit, 0 AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.reference_id, COALESCE((SUM(amvl.debit) - SUM(amvl.credit)), 0) AS op_bl
                                FROM account_move_line AS amvl
                                JOIN res_partner AS rp
                                ON rp.id = amvl.partner_id
                                WHERE parent_state = 'posted' AND rp.customer_rank > 0
                                AND DATE(amvl.date) < '{0}'
                                {2} {3} {5}
                                GROUP BY rp.id, rp.name, rp.reference_id
                                ORDER BY rp.name
                            ) tbl1
                            UNION ALL
                            SELECT partner_id, partner_name, reference_id, 0 AS op_bl, debit AS debit, credit AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.reference_id, COALESCE(SUM(amvl.debit),0) AS debit, COALESCE(SUM(amvl.credit),0) AS credit
                                FROM account_move_line AS amvl
                                JOIN res_partner AS rp
                                ON rp.id = amvl.partner_id
                                WHERE parent_state = 'posted' AND rp.customer_rank > 0
                                AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                                {2} {3} {5}
                                GROUP BY rp.id, rp.name, rp.reference_id
                                ORDER BY rp.name
                            ) tbl2
                        ) tbl3
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id, COALESCE((SUM(amvl.debit) - SUM(amvl.credit)), 0) AS adv_bl
                            FROM account_move_line AS amvl
                            JOIN account_account AS acc ON acc.id=amvl.account_id
                            JOIN res_partner AS rp ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND acc.is_cus_adv_ledger = 'True' AND rp.customer_rank > 0
                            AND DATE(amvl.date) <= '{1}'
                            {2} {4} {6}
                            GROUP BY rp.id, rp.name
                            ORDER BY rp.name
                        ) adv_tbl ON adv_tbl.partner_id = tbl3.partner_id
                        LEFT JOIN 
                        (
                            SELECT rp.id AS partner_id,
                            -- COALESCE(SUM(credit)-SUM(CASE
                            --    WHEN amv.type = 'out_refund' THEN COALESCE(amount_total, 0) ELSE 0
                            -- END), 0) AS net_credit,
                            COALESCE(SUM(CASE
                                WHEN amv.type = 'out_refund' THEN COALESCE(amount_total, 0) ELSE 0
                            END),0) AS net_ret_amt
                            FROM account_move AS amv
                            JOIN account_move_line AS amvl ON amvl.move_id = amv.id
                            JOIN res_partner AS rp
                            ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND rp.customer_rank > 0
                            AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                            {2} {3} {5}
                            GROUP BY rp.id
                        ) cr_tbl ON cr_tbl.partner_id = tbl3.partner_id
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id,
                                COALESCE(SUM(CASE WHEN acc_j.type = 'cash' THEN COALESCE(amount, 0) ELSE 0 END), 0) AS cash_amt,
                                COALESCE(SUM(CASE WHEN acc_j.type = 'bank' THEN COALESCE(amount, 0) ELSE 0 END), 0) AS bank_amt
                            FROM account_payment AS acc_p
                            LEFT JOIN account_journal AS acc_j
                            ON acc_p.journal_id = acc_j.id
                            JOIN res_partner AS rp ON rp.id = acc_p.partner_id
                            WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
                            AND acc_j.type IN ('cash', 'bank')
                            AND acc_p.payment_date BETWEEN '{0}' AND '{1}' AND rp.customer_rank > 0
                            {2}
                            GROUP BY rp.id
                        ) payment_tbl ON payment_tbl.partner_id = tbl3.partner_id
                        GROUP BY tbl3.partner_id, tbl3.partner_name, adv_tbl.adv_bl, tbl3.reference_id, payment_tbl.cash_amt, payment_tbl.bank_amt
                        ORDER BY tbl3.partner_name
                    ) final_tbl
                    LEFT JOIN res_users ru ON ru.id = final_tbl.reference_id
                    LEFT JOIN res_partner rpr ON rpr.id = ru.partner_id
                    {7}
                    GROUP BY final_tbl.partner_id, final_tbl.partner_name, final_tbl.adv_bl, final_tbl.reference_id, rpr.name
                    ORDER BY final_tbl.partner_name
                    """.format(start_date, end_date, customerFilter, acc_filter, adv_acc_filter, account_type_filter, account_type_filter2, refFilter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        data = {
            'model': 'customer.ledger.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'docs': self.env['customer.ledger.report.wizard']
        }

        return data
