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


class SalesReport(models.TransientModel):
    _inherit = "customer.ledger.report.wizard"
    _description = "Customer Ledger"

    marketing_team_lead_id = fields.Many2one('res.users', string="Marketing Team Lead")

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
            sheet.merge_range(0, 0, 1, 6, 'Customer Ledger Report (%s - %s)' % (start_date, end_date), format0)
            sheet.write(2, 0, 'Customer', format1)
            sheet.write(2, 1, 'Marketing Team Lead', format1)
            sheet.write(2, 2, 'Reference', format1)
            sheet.write(2, 3, 'Opening', format1)
            sheet.write(2, 4, 'Debit', format1)
            sheet.write(2, 5, 'Credit', format1)
            sheet.write(2, 6, 'Balance', format1)
        else:
            sheet.merge_range(0, 0, 1, 12, 'Customer Ledger Report (%s - %s)' % (start_date, end_date), format0)
            sheet.write(2, 0, 'Customer', format1)
            sheet.write(2, 1, 'Marketing Team Lead', format1)
            sheet.write(2, 2, 'Reference', format1)
            sheet.write(2, 3, 'Opening', format1)
            sheet.write(2, 4, 'Debit', format1)
            sheet.write(2, 5, 'Credit', format1)
            sheet.write(2, 6, 'Advance', format1)
            sheet.write(2, 7, 'Balance', format1)
            sheet.write(2, 8, 'Total Collection', format1)
            sheet.write(2, 9, 'Cash Amount', format1)
            sheet.write(2, 10, 'Bank Amount', format1)
            sheet.write(2, 11, 'Provision/Discount', format1)
            sheet.write(2, 12, 'Credit Note', format1)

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
                        sheet.write(row, col, rec['marketing_team_lead'], format2)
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
                        sheet.write(row, col, rec['marketing_team_lead'], format2)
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
                        sheet.write(row, col, rec['marketing_team_lead'], format2)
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
                        sheet.write(row, col, rec['marketing_team_lead'], format2)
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
                        sheet.write(row, col, rec['marketing_team_lead'], format2)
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
                    sheet.write(row, col, rec['marketing_team_lead'], format2)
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

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 2, 'Total', format5)
        sheet.write(final_row, final_col + 3, round(total_op, 2), format5)
        sheet.write(final_row, final_col + 4, round(total_debit, 2), format5)
        sheet.write(final_row, final_col + 5, round(total_credit, 2), format5)

        if balance_type == 'adv_recv':
            sheet.write(final_row, final_col + 6, round(total_adv, 2), format5)

            sheet.write(final_row, final_col + 7, round(total_balance, 2), format5)

            sheet.write(final_row, final_col + 8, round(total_net_credit, 2), format5)

            sheet.write(final_row, final_col + 9, round(total_cash_amt, 2), format5)

            sheet.write(final_row, final_col + 10, round(total_bank_amt, 2), format5)

            sheet.write(final_row, final_col + 11, round(total_provision_amt, 2), format5)

            sheet.write(final_row, final_col + 12, round(total_net_ret_amt, 2), format5)
        else:
            sheet.write(final_row, final_col + 6, round(total_balance, 2), format5)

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
        marketing_lead_Filter = ""
        refFilter = ""
        adv_acc_filter = ""
        acc_filter = ""
        account_type_filter = ""

        if partner_id:
            customerFilter = "AND rp.id = %s" % partner_id
        if customer_reference_id:
            refFilter = "AND final_tbl.reference_id = %s" % customer_reference_id
        if self.marketing_team_lead_id:
            marketing_lead_Filter = "AND final_tbl.marketing_team_lead_id = %s" % self.marketing_team_lead_id.id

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
                    rpm.name AS marketing_team_lead, COALESCE(SUM(final_tbl.op_bl),0) AS op_bl, COALESCE(SUM(final_tbl.debit),0) AS debit, 
                    COALESCE(SUM(final_tbl.credit),0) AS credit, COALESCE(final_tbl.adv_bl, 0) AS adv_bl, 
                    COALESCE(SUM(final_tbl.credit - final_tbl.net_ret_amt), 0) AS net_credit, COALESCE(SUM(final_tbl.net_ret_amt), 0) AS net_ret_amt,
                    COALESCE(SUM(final_tbl.cash_amt), 0) AS cash_amt, COALESCE(SUM(final_tbl.bank_amt), 0) AS bank_amt
                    FROM (
                        SELECT tbl3.partner_id AS partner_id, tbl3.partner_name AS partner_name, tbl3.marketing_team_lead_id, tbl3.reference_id, COALESCE(SUM(tbl3.op_bl),0) AS op_bl, COALESCE(SUM(tbl3.debit),0) AS debit, COALESCE(SUM(tbl3.credit),0) AS credit, COALESCE(adv_tbl.adv_bl, 0) AS adv_bl, COALESCE(SUM(cr_tbl.net_ret_amt), 0) AS net_ret_amt, COALESCE(payment_tbl.cash_amt, 0) AS cash_amt, COALESCE(payment_tbl.bank_amt, 0) AS bank_amt
                        FROM(
                            SELECT partner_id, partner_name, marketing_team_lead_id, reference_id, op_bl AS op_bl, 0 AS debit, 0 AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.marketing_team_lead_id, rp.reference_id, COALESCE((SUM(amvl.debit) - SUM(amvl.credit)), 0) AS op_bl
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
                            SELECT partner_id, partner_name, marketing_team_lead_id, reference_id, 0 AS op_bl, debit AS debit, credit AS credit
                            FROM(
                                SELECT rp.id AS partner_id, rp.name AS partner_name, rp.marketing_team_lead_id, rp.reference_id, COALESCE(SUM(amvl.debit),0) AS debit, COALESCE(SUM(amvl.credit),0) AS credit
                                FROM account_move_line AS amvl
                                JOIN res_partner AS rp
                                ON rp.id = amvl.partner_id
                                WHERE parent_state = 'posted' AND rp.customer_rank > 0
                                AND DATE(amvl.date) BETWEEN '{0}' AND '{1}'
                                {2} {3} {5}
                                GROUP BY rp.id, rp.name, rp.marketing_team_lead_id, rp.reference_id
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
                        GROUP BY tbl3.partner_id, tbl3.partner_name, adv_tbl.adv_bl, tbl3.marketing_team_lead_id, tbl3.reference_id, payment_tbl.cash_amt, payment_tbl.bank_amt
                        ORDER BY tbl3.partner_name
                    ) final_tbl
                    LEFT JOIN res_users ru ON ru.id = final_tbl.reference_id
                    LEFT JOIN res_partner rpr ON rpr.id = ru.partner_id
                    LEFT JOIN res_users rum ON rum.id = final_tbl.marketing_team_lead_id
                    LEFT JOIN res_partner rpm ON rpm.id = rum.partner_id
                    WHERE (1=1) {7} {8}
                    GROUP BY final_tbl.partner_id, final_tbl.partner_name, final_tbl.adv_bl, rpm.name, final_tbl.reference_id, rpr.name
                    ORDER BY final_tbl.partner_name
                    """.format(start_date, end_date, customerFilter, acc_filter, adv_acc_filter, account_type_filter, account_type_filter2, refFilter, marketing_lead_Filter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        data = {
            'model': 'customer.ledger.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'docs': self.env['customer.ledger.report.wizard']
        }

        return data