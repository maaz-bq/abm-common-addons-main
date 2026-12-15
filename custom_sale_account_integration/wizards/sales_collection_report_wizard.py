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


class SalesCollectionReportWizard(models.TransientModel):
    _name = "sales.collection.report.wizard"
    _description = "Sales Collection Report"

    file_data = fields.Binary('Sales Collection Report')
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
    marketing_team_lead_id = fields.Many2one('res.users', string="Marketing Team Lead")
    advance_account_ids = fields.Many2many(comodel_name='account.account',
                                           relation='adv_acc_sales_collection_rel',
                                           column1='sales_collection_col',
                                           column2='adv_acc_id_col', string="Advance Accounts",
                                           domain="[('user_type_id.type', '=', 'payable'), ('is_cus_adv_ledger', '=', True)]")
    receive_account_ids = fields.Many2many(comodel_name='account.account',
                                           relation='recv_acc_sales_collection_rel',
                                           column1='sales_collection_col',
                                           column2='recv_acc_id_col', string="Receivable Accounts",
                                           domain="[('user_type_id.type', '=', 'receivable'), ('is_cus_rec_ledger', '=', True)]")
    provision_account_ids = fields.Many2many('account.account',
                                             relation='prv_sales_collection_rel',
                                             column1='sales_collection_col',
                                             column2='prv_acc_id_col',
                                             string="Provision Accounts",
                                             domain="[('user_type_id.type', '!=', 'view')]")
    sale_discount_account_ids = fields.Many2many('account.account',
                                                 relation='sd_sales_collection_rel',
                                                 column1='sales_collection_col',
                                                 column2='sd_acc_id_col',
                                                 string="Sale Discount Accounts",
                                                 domain="[('user_type_id.type', '!=', 'view')]")
    jrv_account_ids = fields.Many2many('account.account',
                                       relation='jrv_sales_collection_rel',
                                       column1='sales_collection_col',
                                       column2='jrv_acc_id_col',
                                       string="JRV Accounts",
                                       domain="[('user_type_id.type', '!=', 'view')]")
    include_zero_balance = fields.Boolean(string='Include Zero Balance')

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

    @api.onchange('customer_reference_id', 'marketing_team_lead_id', 'partner_type')
    def _onchange_customer_reference_id(self):
        domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
        if self.customer_reference_id:
            domain += [('reference_id', '=', self.customer_reference_id.id)]
        if self.marketing_team_lead_id:
            domain += [('marketing_team_lead_id', '=', self.marketing_team_lead_id.id)]
        if self.partner_type:
            domain = domain + [('mobile_customer_type', '=', self.partner_type)]

        return {'domain': {'partner_id': domain}, 'value': {'partner_id': None}}

    # @api.onchange('marketing_team_lead_id')
    # def _onchange_marketing_team_lead_id(self):
    #     if self.marketing_team_lead_id:
    #         return {'domain': {'partner_id': [('marketing_team_lead_id', '=', self.marketing_team_lead_id.id)]}, 'value': {'partner_id': None}}
    #     else:
    #         return {'domain': {'partner_id': []}, 'value': {'partner_id': None}}
    #
    # @api.onchange('partner_type')
    # def _onchange_partner_type(self):
    #     partner_domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
    #     if self.partner_type:
    #         partner_domain = partner_domain + [('mobile_customer_type', '=', self.partner_type)]
    #     return {'domain': {'partner_id': partner_domain}, 'value': {'partner_id': None}}

    @api.onchange('partner_id')
    def _onchange_account_ids(self):
        partner_id = self.partner_id
        if partner_id:
            return {'value': {'advance_account_ids': partner_id.customer_advance_account_id,
                              'receive_account_ids': partner_id.property_account_receivable_id}}
        else:
            return {'value': {'advance_account_ids': None,
                              'receive_account_ids': None}}

    def sales_collection_report_excel(self):
        start_date = datetime.strptime(str(self.start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(self.end_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        partner_id = self.partner_id.id
        customer_reference_id = self.customer_reference_id.id
        marketing_team_lead_id = self.marketing_team_lead_id.id
        adv_acc_ids = tuple(self.advance_account_ids.ids)
        recv_acc_ids = tuple(self.receive_account_ids.ids)
        provision_acc_ids = tuple(self.provision_account_ids.ids)
        sale_discount_acc_ids = tuple(self.sale_discount_account_ids.ids)
        jrv_acc_ids = tuple(self.jrv_account_ids.ids)

        file_name = "Sales Collection Report (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()
        ledger_data = self.sales_collection_report_sql(start_date, end_date, partner_id, customer_reference_id, marketing_team_lead_id, adv_acc_ids, recv_acc_ids, provision_acc_ids, sale_discount_acc_ids, jrv_acc_ids)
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

        sheet = workbook.add_worksheet('Sales Collection Report')

        include_zero_balance = ledger_data['form']['include_zero_balance']

        sheet.merge_range(0, 0, 1, 15, 'Sales Collection Report (%s - %s)' % (start_date, end_date), format0)
        sheet.write(2, 0, 'Customer', format1)
        sheet.write(2, 1, 'Customer Type', format1)
        sheet.write(2, 2, 'Marketing Team Lead', format1)
        sheet.write(2, 3, 'Reference', format1)
        sheet.write(2, 4, 'Opening', format1)
        sheet.write(2, 5, 'Debit', format1)
        sheet.write(2, 6, 'Credit', format1)
        sheet.write(2, 7, 'Advance', format1)
        sheet.write(2, 8, 'Balance', format1)
        sheet.write(2, 9, 'Total Collection', format1)
        sheet.write(2, 10, 'Cash Amount', format1)
        sheet.write(2, 11, 'Bank Amount', format1)
        sheet.write(2, 12, 'Provision', format1)
        sheet.write(2, 13, 'Sales Discount', format1)
        sheet.write(2, 14, 'JRV', format1)
        sheet.write(2, 15, 'Credit Note', format1)

        balance = 0

        total_op = 0
        total_debit = 0
        total_credit = 0
        total_adv = 0
        total_balance = 0
        total_net_credit = 0
        total_cash_amt = 0
        total_bank_amt = 0
        total_provision_amt = 0
        total_sales_discount_amt = 0
        total_jrv_amt = 0
        total_net_ret_amt = 0

        row = 3
        col = 0

        # (non-zero balance)
        if not include_zero_balance:
            for rec in main_data:
                balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])

                if balance != 0:
                    sheet.write(row, col, rec['partner_name'], format2)
                    col = col + 1
                    sheet.write(row, col, rec['customer_type'], format2)
                    col = col + 1
                    sheet.write(row, col, rec['marketing_team_lead'], format2)
                    col = col + 1
                    sheet.write(row, col, rec['ref_name'], format2)
                    col = col + 1
                    sheet.write(row, col, round(rec['op_bl'], 2), format3)
                    total_op = total_op + rec['op_bl']
                    col = col + 1
                    sheet.write(row, col, round(rec['debit'], 2), format3)
                    total_debit = total_debit + rec['debit']
                    col = col + 1
                    sheet.write(row, col, round(rec['credit'], 2), format3)
                    total_credit = total_credit + rec['credit']
                    col = col + 1
                    sheet.write(row, col, round(rec['adv_bl'], 2), format3)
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
                    col = col + 1
                    sheet.write(row, col, round(rec['prv_bl'], 2), format3)
                    total_provision_amt = total_provision_amt + rec['prv_bl']
                    col = col + 1
                    sheet.write(row, col, round(rec['sd_bl'], 2), format3)
                    total_sales_discount_amt = total_sales_discount_amt + rec['prv_bl']
                    col = col + 1
                    sheet.write(row, col, round(rec['jrv_bl'], 2), format3)
                    total_jrv_amt = total_jrv_amt + rec['jrv_bl']
                    col = col + 1
                    sheet.write(row, col, round(rec['net_ret_amt'], 2), format3)
                    total_net_ret_amt = total_net_ret_amt + rec['net_ret_amt']

                    row = row + 1
                    col = 0

        # (zero balance)
        else:
            for rec in main_data:
                balance = rec['op_bl'] + (rec['debit'] - rec['credit'] + rec['adv_bl'])

                sheet.write(row, col, rec['partner_name'], format2)
                col = col + 1
                sheet.write(row, col, rec['customer_type'], format2)
                col = col + 1
                sheet.write(row, col, rec['marketing_team_lead'], format2)
                col = col + 1
                sheet.write(row, col, rec['ref_name'], format2)
                col = col + 1
                sheet.write(row, col, round(rec['op_bl'], 2), format3)
                total_op = total_op + rec['op_bl']
                col = col + 1
                sheet.write(row, col, round(rec['debit'], 2), format3)
                total_debit = total_debit + rec['debit']
                col = col + 1
                sheet.write(row, col, round(rec['credit'], 2), format3)
                total_credit = total_credit + rec['credit']
                col = col + 1
                sheet.write(row, col, round(rec['adv_bl'], 2), format3)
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
                col = col + 1
                sheet.write(row, col, round(rec['prv_bl'], 2), format3)
                total_provision_amt = total_provision_amt + rec['prv_bl']
                col = col + 1
                sheet.write(row, col, round(rec['sd_bl'], 2), format3)
                total_sales_discount_amt = total_sales_discount_amt + rec['prv_bl']
                col = col + 1
                sheet.write(row, col, round(rec['jrv_bl'], 2), format3)
                total_jrv_amt = total_jrv_amt + rec['jrv_bl']
                col = col + 1
                sheet.write(row, col, round(rec['net_ret_amt'], 2), format3)
                total_net_ret_amt = total_net_ret_amt + rec['net_ret_amt']

                row = row + 1
                col = 0

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 3, 'Total', format5)
        sheet.write(final_row, final_col + 4, round(total_op, 2), format5)
        sheet.write(final_row, final_col + 5, round(total_debit, 2), format5)
        sheet.write(final_row, final_col + 6, round(total_credit, 2), format5)
        sheet.write(final_row, final_col + 7, round(total_adv, 2), format5)
        sheet.write(final_row, final_col + 8, round(total_balance, 2), format5)
        sheet.write(final_row, final_col + 9, round(total_net_credit, 2), format5)
        sheet.write(final_row, final_col + 10, round(total_cash_amt, 2), format5)
        sheet.write(final_row, final_col + 11, round(total_bank_amt, 2), format5)
        sheet.write(final_row, final_col + 12, round(total_provision_amt, 2), format5)
        sheet.write(final_row, final_col + 13, round(total_sales_discount_amt, 2), format5)
        sheet.write(final_row, final_col + 14, round(total_jrv_amt, 2), format5)
        sheet.write(final_row, final_col + 15, round(total_net_ret_amt, 2), format5)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Sales Collection Report Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=sales.collection.report.wizard&field=file_data&id=%s&filename=%s' % (
            self.id, file_name),
            'target': 'self',
        }

    def sales_collection_report_html(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id.id
        customer_reference_id = self.customer_reference_id.id
        marketing_team_lead_id = self.marketing_team_lead_id.id
        adv_acc_ids = tuple(self.advance_account_ids.ids)
        recv_acc_ids = tuple(self.receive_account_ids.ids)
        provision_acc_ids = tuple(self.provision_account_ids.ids)
        sale_discount_acc_ids = tuple(self.sale_discount_account_ids.ids)
        jrv_acc_ids = tuple(self.jrv_account_ids.ids)

        # get data from sql
        data = self.sales_collection_report_sql(start_date, end_date, partner_id, customer_reference_id, marketing_team_lead_id, adv_acc_ids, recv_acc_ids, provision_acc_ids, sale_discount_acc_ids, jrv_acc_ids)

        return self.env.ref(
            'custom_sale_account_integration.sales_collection_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                       data=data)

    def sales_collection_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id.id
        customer_reference_id = self.customer_reference_id.id
        marketing_team_lead_id = self.marketing_team_lead_id.id
        adv_acc_ids = tuple(self.advance_account_ids.ids)
        recv_acc_ids = tuple(self.receive_account_ids.ids)
        provision_acc_ids = tuple(self.provision_account_ids.ids)
        sale_discount_acc_ids = tuple(self.sale_discount_account_ids.ids)
        jrv_acc_ids = tuple(self.jrv_account_ids.ids)

        # get data from sql
        data = self.sales_collection_report_sql(start_date, end_date, partner_id, customer_reference_id, marketing_team_lead_id, adv_acc_ids, recv_acc_ids, provision_acc_ids, sale_discount_acc_ids, jrv_acc_ids)

        return self.env.ref(
            'custom_sale_account_integration.sales_collection_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def sales_collection_report_sql(self, start_date, end_date, partner_id, customer_reference_id, marketing_team_lead_id, adv_acc_ids, recv_acc_ids, provision_acc_ids, sale_discount_acc_ids, jrv_acc_ids):

        adv_account_ids = tuple(self.env['account.account'].search(
            [('user_type_id.type', '=', 'payable'), ('is_cus_adv_ledger', '=', True)]).ids)
        recv_account_ids = tuple(self.env['account.account'].search(
            [('user_type_id.type', '=', 'receivable'), ('is_cus_rec_ledger', '=', True)]).ids)

        customerFilter = ""
        marketing_lead_Filter = ""
        refFilter = ""
        adv_acc_filter = ""
        acc_filter = ""
        account_type_filter = ""
        provision_filter = ""
        sale_discount_filter = ""
        jrv_filter = ""

        if partner_id:
            customerFilter = "AND rp.id = %s" % partner_id
        if customer_reference_id:
            refFilter = "AND final_tbl.reference_id = %s" % customer_reference_id
        if marketing_team_lead_id:
            marketing_lead_Filter = "AND final_tbl.marketing_team_lead_id = %s" % marketing_team_lead_id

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

        if len(provision_acc_ids) > 1:
            provision_filter = "AND amvl.account_id IN {0}".format(provision_acc_ids)
        elif len(provision_acc_ids) == 1:
            provision_filter = "AND amvl.account_id = %s" % provision_acc_ids[0]
        else:
            provision_filter = "AND (1!=1)"

        if len(sale_discount_acc_ids) > 1:
            sale_discount_filter = "AND amvl.account_id IN {0}".format(sale_discount_acc_ids)
        elif len(sale_discount_acc_ids) == 1:
            sale_discount_filter = "AND amvl.account_id = %s" % sale_discount_acc_ids[0]
        else:
            sale_discount_filter = "AND (1!=1)"

        if len(jrv_acc_ids) > 1:
            jrv_filter = "AND amvl.account_id IN {0}".format(jrv_acc_ids)
        elif len(jrv_acc_ids) == 1:
            jrv_filter = "AND amvl.account_id = %s" % jrv_acc_ids[0]
        else:
            jrv_filter = "AND (1!=1)"

        data_sql = """
                    SELECT final_tbl.partner_id AS partner_id, final_tbl.partner_name AS partner_name, final_tbl.customer_type,
                    (CASE WHEN final_tbl.customer_type = 'retail' THEN 'Retail Customer' ELSE
                    CASE WHEN final_tbl.customer_type = 'distributor' THEN 'Distributor/Reseller' ELSE
                    CASE WHEN final_tbl.customer_type = 'corporate' THEN 'Corporate Customer' ELSE
                    CASE WHEN final_tbl.customer_type = 'special' THEN 'Special Discount' ELSE ''
                    END END END END) AS customer_type, final_tbl.reference_id, rpr.name AS ref_name,
                    rpm.name AS marketing_team_lead, COALESCE(SUM(final_tbl.op_bl),0) AS op_bl, COALESCE(SUM(final_tbl.debit),0) AS debit, 
                    COALESCE(SUM(final_tbl.credit),0) AS credit, COALESCE(final_tbl.adv_bl, 0) AS adv_bl, COALESCE(SUM(final_tbl.prv_bl), 0) AS prv_bl, COALESCE(SUM(final_tbl.jrv_bl), 0) AS jrv_bl, COALESCE(SUM(final_tbl.sd_bl), 0) AS sd_bl,
                    COALESCE(SUM(final_tbl.credit - final_tbl.net_ret_amt), 0) AS net_credit, COALESCE(SUM(final_tbl.net_ret_amt), 0) AS net_ret_amt,
                    COALESCE(SUM(final_tbl.cash_amt + final_tbl.crv_bl), 0) AS cash_amt, COALESCE(SUM(final_tbl.bank_amt + final_tbl.brv_bl), 0) AS bank_amt
                    FROM (
                        SELECT tbl3.partner_id AS partner_id, tbl3.partner_name AS partner_name, tbl3.customer_type, tbl3.marketing_team_lead_id, tbl3.reference_id, COALESCE(SUM(tbl3.op_bl),0) AS op_bl, COALESCE(SUM(tbl3.debit),0) AS debit, COALESCE(SUM(tbl3.credit),0) AS credit, COALESCE(adv_tbl.adv_bl, 0) AS adv_bl, COALESCE(cr_tbl.net_ret_amt, 0) AS net_ret_amt, COALESCE(payment_tbl.cash_amt, 0) AS cash_amt, COALESCE(payment_tbl.bank_amt, 0) AS bank_amt,
                        COALESCE(prv_tbl.prv_bl, 0) AS prv_bl, COALESCE(jrv_tbl.jrv_bl, 0) AS jrv_bl, COALESCE(sd_tbl.sd_bl, 0) AS sd_bl, COALESCE(crv_tbl.crv_bl, 0) AS crv_bl, COALESCE(brv_tbl.brv_bl, 0) AS brv_bl
                        FROM(
                            SELECT partner_id, partner_name, marketing_team_lead_id, customer_type, reference_id, op_bl AS op_bl, 0 AS debit, 0 AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.mobile_customer_type AS customer_type, rp.marketing_team_lead_id, rp.reference_id, COALESCE((SUM(amvl.debit) - SUM(amvl.credit)), 0) AS op_bl
                                FROM account_move_line AS amvl
                                JOIN res_partner AS rp
                                ON rp.id = amvl.partner_id
                                WHERE parent_state = 'posted' AND rp.customer_rank > 0
                                AND DATE(amvl.date) < '{0}'
                                {2} {3} {5}
                                GROUP BY rp.id, rp.name, rp.marketing_team_lead_id, rp.reference_id
                                ORDER BY rp.name
                            ) tbl1
                            UNION ALL
                            SELECT partner_id, partner_name, marketing_team_lead_id, customer_type, reference_id, 0 AS op_bl, debit AS debit, 0 AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.mobile_customer_type AS customer_type, rp.marketing_team_lead_id, rp.reference_id, COALESCE(SUM(amvl.debit),0) AS debit
                                FROM account_move_line AS amvl
                                LEFT JOIN account_journal AS acc_j ON amvl.journal_id = acc_j.id
                                LEFT JOIN res_partner AS rp ON rp.id = amvl.partner_id
                                WHERE parent_state = 'posted' AND rp.customer_rank > 0 AND acc_j.type = 'sale'
                                AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                                {2} {3} {5}
                                GROUP BY rp.id, rp.name, rp.marketing_team_lead_id, rp.reference_id
                                ORDER BY rp.name
                            ) tbl2
                            UNION ALL
                            SELECT partner_id, partner_name, marketing_team_lead_id, customer_type, reference_id, 0 AS op_bl, 0 AS debit, credit AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.mobile_customer_type AS customer_type, rp.marketing_team_lead_id, rp.reference_id, COALESCE(SUM(amvl.credit),0) AS credit
                                FROM account_move_line AS amvl
                                JOIN res_partner AS rp
                                ON rp.id = amvl.partner_id
                                WHERE parent_state = 'posted' AND rp.customer_rank > 0
                                AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                                {2} {3} {5}
                                GROUP BY rp.id, rp.name, rp.marketing_team_lead_id, rp.reference_id
                                ORDER BY rp.name
                            ) tbl4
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
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id,
                                COALESCE(SUM(amvl.debit - amvl.credit), 0) AS prv_bl
                            FROM account_move_line AS amvl
                            JOIN res_partner AS rp ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND rp.customer_rank > 0
                            AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                            {2} {9}
                            GROUP BY rp.id
                        ) prv_tbl ON prv_tbl.partner_id = tbl3.partner_id
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id,
                                COALESCE(SUM(amvl.debit - amvl.credit), 0) AS sd_bl
                            FROM account_move_line AS amvl
                            JOIN res_partner AS rp ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND rp.customer_rank > 0
                            AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                            {2} {10}
                            GROUP BY rp.id
                        ) sd_tbl ON sd_tbl.partner_id = tbl3.partner_id
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id,
                                COALESCE(SUM(amvl.debit - amvl.credit), 0) AS jrv_bl
                            FROM account_move_line AS amvl
                            JOIN res_partner AS rp ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND rp.customer_rank > 0
                            AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                            {2} {11}
                            GROUP BY rp.id
                        ) jrv_tbl ON jrv_tbl.partner_id = tbl3.partner_id
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id,
                                COALESCE(SUM(amvl.credit), 0) AS crv_bl
                            FROM account_move_line AS amvl
                            LEFT JOIN account_journal AS acc_j ON amvl.journal_id = acc_j.id
                            LEFT JOIN res_partner AS rp ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND rp.customer_rank > 0
                            AND DATE(amvl.date) BETWEEN '{0}' AND '{1}' AND acc_j.code = 'CRV'
                            {2}
                            GROUP BY rp.id
                        ) crv_tbl ON crv_tbl.partner_id = tbl3.partner_id
                        LEFT JOIN
                        (
                            SELECT rp.id AS partner_id,
                                COALESCE(SUM(amvl.credit), 0) AS brv_bl
                            FROM account_move_line AS amvl
                            LEFT JOIN account_journal AS acc_j ON amvl.journal_id = acc_j.id
                            LEFT JOIN res_partner AS rp ON rp.id = amvl.partner_id
                            WHERE parent_state = 'posted' AND rp.customer_rank > 0
                            AND DATE(amvl.date) BETWEEN '{0}' AND '{1}' AND acc_j.code = 'BRV'
                            {2}
                            GROUP BY rp.id
                        ) brv_tbl ON brv_tbl.partner_id = tbl3.partner_id
                        GROUP BY tbl3.partner_id, tbl3.partner_name, adv_tbl.adv_bl, tbl3.customer_type, tbl3.marketing_team_lead_id, tbl3.reference_id, payment_tbl.cash_amt, payment_tbl.bank_amt, cr_tbl.net_ret_amt, prv_tbl.prv_bl, jrv_tbl.jrv_bl, sd_tbl.sd_bl, crv_tbl.crv_bl, brv_tbl.brv_bl
                        ORDER BY tbl3.partner_name
                    ) final_tbl
                    LEFT JOIN res_users ru ON ru.id = final_tbl.reference_id
                    LEFT JOIN res_partner rpr ON rpr.id = ru.partner_id
                    LEFT JOIN res_users rum ON rum.id = final_tbl.marketing_team_lead_id
                    LEFT JOIN res_partner rpm ON rpm.id = rum.partner_id
                    WHERE (1=1) {7} {8}
                    GROUP BY final_tbl.partner_id, final_tbl.partner_name, final_tbl.customer_type, final_tbl.adv_bl, rpm.name, final_tbl.reference_id, rpr.name
                    ORDER BY final_tbl.partner_name;
                    """.format(start_date, end_date, customerFilter, acc_filter, adv_acc_filter, account_type_filter, account_type_filter2, refFilter, marketing_lead_Filter, provision_filter, sale_discount_filter, jrv_filter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        data = {
            'model': 'customer.ledger.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'docs': self.env['customer.ledger.report.wizard']
        }

        return data
