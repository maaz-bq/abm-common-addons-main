from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError

from datetime import datetime, timedelta
import calendar
from dateutil.relativedelta import relativedelta

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class GroupWiseAccountSummary(models.TransientModel):
    _name = "group.wise.account.summary.wizard"
    _description = "Group wise Summary Report"

    file_data = fields.Binary('Group wise Summary Report')

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    account_tag_ids = fields.Many2many('account.account.tag', string='Account Groups')
    account_ids = fields.Many2many('account.account', string='Accounts')
    include_op_balance = fields.Boolean(string='Include Opening', default=True)
    include_details = fields.Boolean(string='Include Details', default=True)
    set_accounts = fields.Boolean(string='Set Accounts', default=True)
    books_title_id = fields.Many2one('account.books.title', string='Report Title')
    report_type = fields.Selection([
        ('01', 'Book wise'),
        ('02', 'Group wise'),
    ], string='Report Type', required=True, default='01')

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        if self.start_date > self.end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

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
        string='Date Range', default='today'
    )

    @api.onchange('report_type', 'books_title_id', 'account_tag_ids', 'set_accounts')
    def _onchange_books_title_id(self):
        if self.report_type == '01':
            if self.books_title_id:
                title_tag_ids = self.books_title_id.account_tag_ids.ids
                title_account_ids = self.books_title_id.account_ids.ids
                if title_tag_ids:
                    account_tag_ids_value = title_tag_ids
                    account_tag_ids_domain = [('id', 'in', title_tag_ids)]
                else:
                    account_tag_ids_value = None
                    account_tag_ids_domain = []
                # Accounts picker is limited to the Report Title's accounts.
                account_ids_domain = [('id', 'in', title_account_ids or [0])]
                if self.set_accounts:
                    account_ids_value = title_account_ids or None
                else:
                    account_ids_value = None
                return {
                    'domain': {
                        'account_tag_ids': account_tag_ids_domain,
                        'account_ids': account_ids_domain,
                    },
                    'value': {
                        'account_ids': account_ids_value,
                        'account_tag_ids': account_tag_ids_value,
                    },
                }
            return {
                'domain': {'account_ids': [('id', 'in', [0])]},
                'value': {'account_tag_ids': None, 'account_ids': None},
            }

        elif self.report_type == '02':
            if self.account_tag_ids:
                account_ids = self.env['account.account'].search(
                    [('tag_ids', 'in', self.account_tag_ids.ids)],
                ).ids
                if self.set_accounts:
                    account_ids_value = account_ids
                else:
                    account_ids_value = None
                return {
                    'domain': {'account_ids': [('id', 'in', account_ids or [0])]},
                    'value': {'account_ids': account_ids_value},
                }
            return {
                'domain': {'account_ids': [('id', 'in', [0])]},
                'value': {'account_ids': None},
            }

    # @api.onchange('account_tag_ids')
    # def _onchange_get_account_ids(self):
    #     if self.account_tag_ids:
    #         account_ids = self.env['account.account'].search([('tag_ids', '=', self.account_tag_ids.ids)]).mapped('id')
    #         return {'domain': {'account_ids': [('id', 'in', account_ids)]}, 'value': {'account_ids': account_ids}}
    #     else:
    #         return {'domain': {'account_ids': [('id', 'in', None)]}, 'value': {'account_ids': None}}

    def group_wise_account_summary_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        include_op_balance = self.include_op_balance
        account_tag_ids = self.account_tag_ids
        account_ids = self.account_ids.ids

        # get data from sql
        data = self.group_wise_account_summary_sql(start_date, end_date, include_op_balance, account_tag_ids,
                                                   account_ids)

        return self.env.ref('account_dynamic_reports.report_group_wise_account_summary_pdf').with_context(
            landscape=False).report_action(self, data=data)

    def group_wise_account_summary_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        include_op_balance = self.include_op_balance
        account_tag_ids = self.account_tag_ids
        account_ids = self.account_ids.ids

        # get data from sql
        data = self.group_wise_account_summary_sql(start_date, end_date, include_op_balance, account_tag_ids,
                                                   account_ids)

        start_date = datetime.strptime(str(self.start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(self.end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        header_name = data['form']['books_title_id'][1] if data['form']['report_type'] == '01' and data['form'][
            'books_title_id'] else 'Group wise Account Summary'

        file_name = "%s (%s - %s).xlsx" % (header_name, start_date, end_date)
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        # main header formatting
        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        # column header formatting
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('right')
        format3.set_border()

        # body formatting
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('center')
        format5.set_border()
        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format6.set_align('right')
        format6.set_border()

        # grand total formatting
        format7 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format7.set_border()
        format8 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format9.set_border()

        sheet = workbook.add_worksheet('%s' % data['form'][
            'books_title_id'][1] if data['form']['report_type'] == '01' and data['form'][
            'books_title_id'] else 'Group wise Account Summary')

        if data['form']['include_op_balance']:
            sheet.merge_range(0, 0, 2, 5, '%s' % (
                data['form']['books_title_id'][1] if data['form']['report_type'] == '01' and data['form'][
            'books_title_id'] else 'Group wise Account Summary'), format0)

            sheet.merge_range(3, 0, 3, 2, 'Start Date: {0}\nEnd Date: {1}'.format(start_date, end_date), format1)
            sheet.merge_range(3, 3, 3, 5, 'Account Group(s): {0}'.format(data['account_group_names']), format1)

            sheet.write(4, 0, 'SL.', format2)
            sheet.write(4, 1, 'ACCOUNT', format1)
            sheet.write(4, 2, 'OPENING', format3)
            sheet.write(4, 3, 'DEBIT', format3)
            sheet.write(4, 4, 'CREDIT', format3)
            sheet.write(4, 5, 'BALANCE', format3)

            sl_no = 1
            total_op = 0
            total_debit = 0
            total_credit = 0
            balance = 0
            total_balance = 0

            row = 5
            col = 0

            for rec in data['csr']:
                if rec['op_amt'] != 0 or rec['debit'] != 0 or rec['credit'] != 0:
                    sheet.write(row, col, sl_no, format5)
                    sheet.write(row, col + 1, rec['acc_name'], format4)
                    sheet.write(row, col + 2, round(rec['op_amt'], 2), format6)
                    total_op = total_op + rec['op_amt']
                    sheet.write(row, col + 3, round(rec['debit'], 2), format6)
                    total_debit = total_debit + rec['debit']
                    sheet.write(row, col + 4, round(rec['credit'], 2), format6)
                    total_credit = total_credit + rec['credit']
                    balance = rec['op_amt'] + (rec['debit'] - rec['credit'])
                    sheet.write(row, col + 5, round(balance, 2), format6)
                    total_balance = total_balance + balance

                    sl_no = sl_no + 1
                    row = row + 1

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format9)
            sheet.write(final_row, final_col + 2, round(total_op, 2), format9)
            sheet.write(final_row, final_col + 3, round(total_debit, 2), format9)
            sheet.write(final_row, final_col + 4, round(total_credit, 2), format9)
            sheet.write(final_row, final_col + 5, round(total_balance, 2), format9)

            if data['form']['include_details']:
                sheet2 = workbook.add_worksheet('Details')

                sheet2.merge_range(0, 0, 2, 7, 'Details', format0)

                sheet2.merge_range(3, 0, 3, 3, 'Start Date: {0}\nEnd Date: {1}'.format(start_date, end_date), format1)
                sheet2.merge_range(3, 4, 3, 7, 'Account Group(s): {0}'.format(data['account_group_names']), format1)

                sheet2.write(4, 0, 'DATE', format2)
                sheet2.write(4, 1, 'JRNL', format1)
                sheet2.write(4, 2, 'PARTNER', format1)
                sheet2.write(4, 3, 'REF', format1)
                sheet2.write(4, 4, 'USER', format1)
                sheet2.write(4, 5, 'DEBIT', format3)
                sheet2.write(4, 6, 'CREDIT', format3)
                sheet2.write(4, 7, None, format3)

                total_debit = 0
                total_credit = 0
                total_balance = 0

                head_row = 5
                head_col = 0

                for rec in data['details_list']:
                    total_acc_debit = 0
                    total_acc_credit = 0
                    total_acc_balance = 0

                    if rec['debit'] != 0 or rec['credit'] != 0:
                        sheet2.merge_range(head_row, head_col, head_row, head_col + 4, rec['acc_name'], format7)
                        head_col = head_col + 5
                        sheet2.write(head_row, head_col, None, format9)
                        head_col = head_col + 1
                        total_debit = total_debit + rec['debit']
                        sheet2.write(head_row, head_col, None, format9)
                        head_col = head_col + 1
                        total_credit = total_credit + rec['credit']
                        sheet2.write(head_row, head_col, None, format9)
                        total_balance = total_balance + (rec['debit'] - rec['credit'])

                        head_row = head_row + 1
                        head_col = 0

                        body_row = head_row
                        body_col = 0

                        for rec2 in rec['line_list']:
                            if rec2['debit'] != 0 or rec2['credit'] != 0:
                                line_date = datetime.strptime(str(rec2['date']), '%Y-%m-%d').strftime('%d-%b-%Y')
                                sheet2.write(body_row, body_col, line_date, format5)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['jrnl'], format5)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['partner'], format4)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['ref'], format4)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['user'], format4)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, round(rec2['debit'], 2), format6)
                                body_col = body_col + 1
                                total_acc_debit = total_acc_debit + rec2['debit']
                                sheet2.write(body_row, body_col, round(rec2['credit'], 2), format6)
                                body_col = body_col + 1
                                total_acc_credit = total_acc_credit + rec2['credit']
                                sheet2.write(body_row, body_col, None, format6)

                                total_acc_balance = total_acc_balance + (rec2['debit'] - rec2['credit'])

                                body_row = body_row + 1
                                body_col = 0

                        final_row = body_row
                        final_col = 0

                        sheet2.merge_range(final_row, final_col, final_row, final_col + 4, 'TOTAL', format9)
                        final_col = final_col + 5
                        sheet2.write(final_row, final_col, round(total_acc_debit, 2), format9)
                        final_col = final_col + 1
                        sheet2.write(final_row, final_col, round(total_acc_credit, 2), format9)
                        final_col = final_col + 1
                        sheet2.write(final_row, final_col, round(total_acc_balance, 2), format9)

                        head_row = final_row + 1

        else:
            sheet.merge_range(0, 0, 2, 4, '%s' % (
                data['form']['books_title_id'][1] if data['form']['report_type'] == '01' and data['form'][
            'books_title_id'] else 'Group wise Account Summary'), format0)

            sheet.merge_range(3, 0, 3, 2, 'Start Date: {0}\nEnd Date: {1}'.format(start_date, end_date), format1)
            sheet.merge_range(3, 3, 3, 4, 'Account Group(s): {0}'.format(data['account_group_names']), format1)

            sheet.write(4, 0, 'Sl.', format2)
            sheet.write(4, 1, 'Account', format1)
            sheet.write(4, 2, 'Debit', format3)
            sheet.write(4, 3, 'Credit', format3)
            sheet.write(4, 4, 'Balance', format3)

            sl_no = 1
            total_debit = 0
            total_credit = 0
            balance = 0
            total_balance = 0

            row = 5
            col = 0

            for rec in data['csr']:
                if rec['debit'] != 0 or rec['credit'] != 0:
                    sheet.write(row, col, sl_no, format5)
                    sheet.write(row, col + 1, rec['acc_name'], format4)
                    sheet.write(row, col + 2, round(rec['debit'], 2), format6)
                    total_debit = total_debit + rec['debit']
                    sheet.write(row, col + 3, round(rec['credit'], 2), format6)
                    total_credit = total_credit + rec['credit']
                    balance = rec['debit'] - rec['credit']
                    sheet.write(row, col + 4, round(balance, 2), format6)
                    total_balance = total_balance + balance

                    sl_no = sl_no + 1
                    row = row + 1

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format9)
            sheet.write(final_row, final_col + 2, round(total_debit, 2), format9)
            sheet.write(final_row, final_col + 3, round(total_credit, 2), format9)
            sheet.write(final_row, final_col + 4, round(total_balance, 2), format9)

            if data['form']['include_details']:
                sheet2 = workbook.add_worksheet('Details')

                sheet2.merge_range(0, 0, 2, 7, 'Details', format0)

                sheet2.merge_range(3, 0, 3, 3, 'Start Date: {0}\nEnd Date: {1}'.format(start_date, end_date), format1)
                sheet2.merge_range(3, 4, 3, 7, 'Account Group(s): {0}'.format(data['account_group_names']), format1)

                sheet2.write(4, 0, 'DATE', format2)
                sheet2.write(4, 1, 'JRNL', format1)
                sheet2.write(4, 2, 'PARTNER', format1)
                sheet2.write(4, 3, 'REF', format1)
                sheet2.write(4, 4, 'USER', format1)
                sheet2.write(4, 5, 'DEBIT', format3)
                sheet2.write(4, 6, 'CREDIT', format3)
                sheet2.write(4, 7, None, format3)

                total_debit = 0
                total_credit = 0
                total_balance = 0

                head_row = 5
                head_col = 0

                for rec in data['details_list']:
                    total_acc_debit = 0
                    total_acc_credit = 0
                    total_acc_balance = 0
                    if rec['debit'] != 0 or rec['credit'] != 0:
                        sheet2.merge_range(head_row, head_col, head_row, head_col + 4, rec['acc_name'], format7)
                        head_col = head_col + 5
                        sheet2.write(head_row, head_col, None, format9)
                        head_col = head_col + 1
                        total_debit = total_debit + rec['debit']
                        sheet2.write(head_row, head_col, None, format9)
                        head_col = head_col + 1
                        total_credit = total_credit + rec['credit']
                        sheet2.write(head_row, head_col, None, format9)
                        total_balance = total_balance + (rec['debit'] - rec['credit'])

                        head_row = head_row + 1
                        head_col = 0

                        body_row = head_row
                        body_col = 0

                        for rec2 in rec['line_list']:
                            if rec2['debit'] != 0 or rec2['credit'] != 0:
                                line_date = datetime.strptime(str(rec2['date']), '%Y-%m-%d').strftime('%d-%b-%Y')
                                sheet2.write(body_row, body_col, line_date, format5)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['jrnl'], format5)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['partner'], format4)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['ref'], format4)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, rec2['user'], format4)
                                body_col = body_col + 1
                                sheet2.write(body_row, body_col, round(rec2['debit'], 2), format6)
                                body_col = body_col + 1
                                total_acc_debit = total_acc_debit + rec2['debit']
                                sheet2.write(body_row, body_col, round(rec2['credit'], 2), format6)
                                body_col = body_col + 1
                                total_acc_credit = total_acc_credit + rec2['credit']
                                sheet2.write(body_row, body_col, None, format6)

                                total_acc_balance = total_acc_balance + (rec2['debit'] - rec2['credit'])

                                body_row = body_row + 1
                                body_col = 0

                        final_row = body_row
                        final_col = 0

                        sheet2.merge_range(final_row, final_col, final_row, final_col + 4, 'TOTAL', format9)
                        final_col = final_col + 5
                        sheet2.write(final_row, final_col, round(total_acc_debit, 2), format9)
                        final_col = final_col + 1
                        sheet2.write(final_row, final_col, round(total_acc_credit, 2), format9)
                        final_col = final_col + 1
                        sheet2.write(final_row, final_col, round(total_acc_balance, 2), format9)

                        head_row = final_row + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': '%s' % data['form']['books_title_id'][1] if data['form']['report_type'] == '01' and data['form'][
            'books_title_id'] else 'Group wise Account Summary',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=group.wise.account.summary.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def group_wise_account_summary_sql(self, start_date, end_date, include_op_balance, account_tag_ids, account_ids):
        openingFilter = ""
        accountFilter = ""

        acc_ids = tuple(account_ids)

        if include_op_balance:
            openingFilter = "SUM(CASE WHEN DATE(amvl.date) < '%s' THEN COALESCE(balance, 0) ELSE 0 END) AS op_amt, " % start_date

        if len(acc_ids) > 1:
            accountFilter = "AND amvl.account_id IN {0}".format(acc_ids)
        else:
            if len(acc_ids) > 1:
                accountFilter = "AND amvl.account_id IN {0}".format(acc_ids)
            elif len(acc_ids) == 1:
                accountFilter = "AND amvl.account_id = {0}".format(acc_ids[0])
            else:
                raise ValidationError(_('No account(s) available.'))
        # print('start_time', datetime.now())
        data_sql = """
                    SELECT coa.id AS acc_id, coa.name AS acc_name, {0}
                        SUM(CASE WHEN DATE(amvl.date) BETWEEN '{1}' AND '{2}' THEN COALESCE(debit, 0) ELSE 0 END) AS debit,
                        SUM(CASE WHEN DATE(amvl.date) BETWEEN '{1}' AND '{2}' THEN COALESCE(credit, 0) ELSE 0 END) AS credit
                    FROM account_move_line amvl
                    JOIN account_account coa ON coa.id = amvl.account_id
                    WHERE amvl.parent_state='posted' {3}
                    GROUP BY coa.id, acc_name
                    ORDER BY acc_name
                    """.format(openingFilter, start_date, end_date, accountFilter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        details_list = []

        if self.include_details:
            data_details_sql = """
                        SELECT acc_tbl.acc_id, acc_tbl.date, aj.code AS jrnl, acc_tbl.partner_id, acc_tbl.create_uid AS user_id, acc_tbl.ref, COALESCE(SUM(acc_tbl.debit), 2) AS debit, COALESCE(SUM(acc_tbl.credit), 2) AS credit
                        FROM(
                            SELECT coa.id AS acc_id, coa.name AS acc_name, amvl.date AS date, amvl.journal_id, amvl.partner_id AS partner_id, amvl.move_name AS ref, amvl.create_uid,
                                SUM(CASE WHEN DATE(amvl.date) BETWEEN '{0}' AND '{1}' THEN COALESCE(debit, 0) ELSE 0 END) AS debit,
                                SUM(CASE WHEN DATE(amvl.date) BETWEEN '{0}' AND '{1}' THEN COALESCE(credit, 0) ELSE 0 END) AS credit
                            FROM account_move_line amvl
                            JOIN account_account coa ON coa.id = amvl.account_id
                            WHERE amvl.parent_state='posted' {2}
                            GROUP BY acc_id, date, acc_name, partner_id, amvl.journal_id, amvl.move_name, amvl.create_uid
                            ORDER BY acc_name
                        ) acc_tbl
                        LEFT JOIN account_journal aj ON aj.id = acc_tbl.journal_id
                        GROUP BY acc_tbl.acc_id, acc_tbl.acc_name, acc_tbl.date, aj.code, acc_tbl.ref, acc_tbl.partner_id, acc_tbl.create_uid
                        ORDER BY acc_tbl.acc_name, acc_tbl.date, aj.code, acc_tbl.ref
                        """.format(start_date, end_date, accountFilter)
            self.env.cr.execute(data_details_sql)
            data_details_list = self.env.cr.dictfetchall()
            # print('mid_time---', datetime.now())
            for head_rec in data_list:
                line_list = []
                for child_rec in data_details_list:
                    if head_rec['acc_id'] == child_rec['acc_id']:
                        vals2 = {
                            'date': child_rec['date'],
                            'jrnl': child_rec['jrnl'] or '',
                            'partner': self.env['res.partner'].browse(child_rec['partner_id']).name or '',
                            'ref': child_rec['ref'],
                            'user': self.env['res.users'].browse(child_rec['user_id']).name or '',
                            'debit': child_rec['debit'],
                            'credit': child_rec['credit']
                        }
                        line_list.append(vals2)
                    else:
                        continue
                vals = {
                    'acc_name': head_rec['acc_name'],
                    'debit': head_rec['debit'],
                    'credit': head_rec['credit'],
                    'line_list': line_list
                }
                details_list.append(vals)

        account_group_names = [rec.name for rec in account_tag_ids]
        # print('end_time', datetime.now())
        data = {
            'model': "group.wise.account.summary.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'details_list': details_list,
            'account_group_names': ', '.join(account_group_names)
        }
        return data
