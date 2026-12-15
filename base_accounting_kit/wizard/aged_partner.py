import time

from dateutil.relativedelta import relativedelta

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO

from odoo import fields, models, api, _
from odoo.exceptions import UserError


class AccountAgedTrialBalance(models.TransientModel):
    _name = 'account.aged.trial.balance'
    _inherit = 'account.common.partner.report'
    _description = 'Account Aged Trial balance Report'

    file_data = fields.Binary('Aged Balance Report')

    journal_ids = fields.Many2many('account.journal', string='Journals',
                                   required=True)
    period_length = fields.Integer(string='Period Length (days)',
                                   required=True, default=30)
    date_from = fields.Date(default=lambda *a: time.strftime('%Y-%m-%d'))
    partner_ids = fields.Many2many('res.partner', string='Partners', required=True)
    
    account_ids = fields.Many2many('account.account', string="Accounts")
    
    def _print_report(self, data):

        res = {}
        data = self.pre_print_report(data)
        data['form'].update(self.read(['period_length'])[0])
        data['partner_ids'] = self.partner_ids.ids
        data['account_ids'] = self.account_ids.ids
        period_length = data['form']['period_length']
        if period_length <= 0:
            raise UserError(_('You must set a period length greater than 0.'))
        if not data['form']['date_from']:
            raise UserError(_('You must set a start date.'))

        start = data['form']['date_from']

        for i in range(5)[::-1]:
            stop = start - relativedelta(days=period_length - 1)
            res[str(i)] = {
                'name': (i != 0 and (
                            str((5 - (i + 1)) * period_length) + '-' + str(
                        (5 - i) * period_length)) or (
                                     '+' + str(4 * period_length))),
                'stop': start.strftime('%Y-%m-%d'),
                'start': (i != 0 and stop.strftime('%Y-%m-%d') or False),
            }
            start = stop - relativedelta(days=1)
        data['form'].update(res)
        return self.env.ref(
            'base_accounting_kit.action_report_aged_partner_balance').with_context(
            landscape=True).report_action(self, data=data)

    def generate_xlsx_report(self):

        file_name = "Aged Partner Balance.xlsx"
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)
        worksheet = workbook.add_worksheet('Aged Partner Balance')

        report_data = self.check_report_xlsx()

        # Set up styles
        header_format_center = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        header_format_left = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        cell_format = workbook.add_format({'border': 1, 'valign': 'vcenter'})
        monetary_format = workbook.add_format({'border': 1, 'align': 'right', 'valign': 'vcenter', 'num_format': '#,##0.00'})

        # Write header
        worksheet.merge_range('A1:H1', 'Aged Partner Balance', header_format_left)
        worksheet.merge_range('A3:B3', 'Start Date:', header_format_left)
        worksheet.merge_range('C3:D3', report_data['data'].get('date_from', ''), cell_format)
        worksheet.merge_range('E3:F3', 'Period Length (days):', header_format_left)
        worksheet.merge_range('G3:H3', report_data['data'].get('period_length', ''), cell_format)
        worksheet.merge_range('A4:B4', "Partner's:", header_format_left)
        if report_data['data']['result_selection'] == 'customer':
            worksheet.merge_range('C4:D4', 'Receivable Accounts', cell_format)
        elif report_data['data']['result_selection'] == 'supplier':
            worksheet.merge_range('C4:D4', 'Payable Accounts', cell_format)
        else:
            worksheet.merge_range('C4:D4', 'Receivable and Payable Accounts', cell_format)

        worksheet.merge_range('E4:F4', 'Target Moves:', header_format_left)
        if report_data['data']['target_move'] == 'all':
            worksheet.merge_range('G4:H4', 'All Entries', cell_format)
        else:
            worksheet.merge_range('G4:H4', 'All Posted Entries', cell_format)

        # Headers for the table
        headers = ['Partners', 'Not due', report_data['data']['4']['name'], report_data['data']['3']['name'], report_data['data']['2']['name'], report_data['data']['1']['name'], report_data['data']['0']['name'], 'Total']
        for col_num, header in enumerate(headers):
            worksheet.write(7, col_num, header, header_format_center)

        # Write data
        row = 8
        for partner in report_data['movelines']:
            worksheet.write(row, 0, partner['name'], cell_format)
            worksheet.write(row, 1, partner['direction'], monetary_format)
            worksheet.write(row, 2, partner.get('4', 0), monetary_format)
            worksheet.write(row, 3, partner.get('3', 0), monetary_format)
            worksheet.write(row, 4, partner.get('2', 0), monetary_format)
            worksheet.write(row, 5, partner.get('1', 0), monetary_format)
            worksheet.write(row, 6, partner.get('0', 0), monetary_format)
            worksheet.write(row, 7, partner.get('total', 0), monetary_format)
            row += 1

        # Adjust column widths
        worksheet.set_column('A:H', 20)
        worksheet.freeze_panes(8, 0)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Aged Partner Balance',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=account.aged.trial.balance&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }

    def check_report_xlsx(self):
        if self.result_selection == 'customer':
            account_type = ['receivable']
        elif self.result_selection == 'supplier':
            account_type = ['payable']
        else:
            account_type = ['payable', 'receivable']

        date_from = self.date_from.strftime("%Y-%m-%d")
        target_move = self.target_move
        partner_id_list = self.partner_ids.ids
        period_length = self.period_length
        account_ids = self.account_ids.ids
        
        movelines, total, dummy = self.env['report.base_accounting_kit.report_agedpartnerbalance']._get_partner_move_lines(account_type, date_from, target_move, partner_id_list, period_length, account_ids)

        res = {
            'date_from': date_from,
            'period_length': period_length,
            'result_selection': self.result_selection,
            'target_move': target_move
        }
        start = self.date_from

        for i in range(5)[::-1]:
            stop = start - relativedelta(days=period_length - 1)
            res[str(i)] = {
                'name': (i != 0 and (
                            str((5 - (i + 1)) * period_length) + '-' + str(
                        (5 - i) * period_length)) or (
                                     '+' + str(4 * period_length))),
                'stop': start.strftime('%Y-%m-%d'),
                'start': (i != 0 and stop.strftime('%Y-%m-%d') or False),
            }
            start = stop - relativedelta(days=1)

        return {
            'data': res,
            'movelines': movelines,
            'get_direction': total,
        }
