from datetime import date
from calendar import monthrange
import datetime
from odoo import fields, models

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class TargetAchievementWizard(models.TransientModel):
    _name = "team.target.achievement.report.wizard"
    _description = "Target Achievement Report Wizard"

    excel_file_data = fields.Binary('Team Target Achievement Report')
    year = fields.Selection(
        [(str(yearno), str(yearno)) for yearno in range(2021, ((datetime.date.today().year) + 5))],
        default=datetime.date.today().year, string='Year', required=True)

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
    account_id = fields.Many2one('account.account', string='Accounts')

    def team_target_achievement_report_pdf(self):
        year = self.year
        month = self.month
        account_id = self.account_id.id

        # get data from sql
        data = self.team_target_achievement_report_sql(year, month, account_id)

        return self.env.ref('custom_salesperson_target.team_target_achievement_report_id').with_context(
            landscape=True).report_action(self, data=data)

    def team_target_achievement_report_excel(self):
        year = self.year
        month = self.month
        account_id = self.account_id.id

        file_name = "Team Target Achievement Report (%s - %s).xlsx" % (month, year)
        file_pointer = BytesIO()
        # get data from sql
        data = self.team_target_achievement_report_sql(year, month, account_id)
        workbook = xlsxwriter.Workbook(file_pointer)


        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_text_wrap()
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format3.set_border()

        sheet = workbook.add_worksheet('{0} Sales Report-{1}'.format(data['month'], data['year']))

        sheet.merge_range(0, 0, 1, 14, '{0} Sales Report-{1}'.format(data['month'], data['year']), format0)
        sheet.write(2, 0, 'Date', format1)
        sheet.write(2, 1, 'Sales Banani', format1)
        sheet.write(2, 2, 'Sales Factory', format1)
        sheet.write(2, 3, 'Sales Mirpur', format1)
        sheet.write(2, 4, 'Service Banani', format1)
        sheet.write(2, 5, 'Total Sales', format1)
        sheet.write(2, 6, 'Budgeted Amount', format1)
        sheet.write(2, 7, 'Budgeted Variance', format1)
        sheet.write(2, 8, 'Achieved Percentage', format1)
        sheet.write(2, 9, 'Cash Collection', format1)
        sheet.write(2, 10, 'Bank Received', format1)
        sheet.write(2, 11, 'Total Collection', format1)
        sheet.write(2, 12, 'Accounts Receivable Position', format1)
        sheet.write(2, 13, 'Service Schedule', format1)
        sheet.write(2, 14, 'Service Executed', format1)

        t_sale_banani = 0
        t_sale_factory = 0
        t_sale_mirpur = 0
        t_service_banani = 0
        t_total_sale = 0
        t_target_amt = 0
        t_diff_amt = 0
        t_achieve_perc = 0
        t_cash_amt = 0
        t_bank_amt = 0
        t_total_collec = 0
        t_rec_amt = 0
        t_service = 0
        t_service_exec = 0

        rec_amt = data['op_balance']

        row = 3
        col = 0
        for rec in data['csr']:
            sheet.write(row, col, rec['tr_date'], format2)
            sheet.write(row, col + 1, rec['sales_banani'], format2)
            t_sale_banani = t_sale_banani + rec['sales_banani']
            sheet.write(row, col + 2, rec['sales_factory'], format2)
            t_sale_factory = t_sale_factory + rec['sales_factory']
            sheet.write(row, col + 3, rec['sales_mirpur'], format2)
            t_sale_mirpur = t_sale_mirpur + rec['sales_mirpur']
            sheet.write(row, col + 4, rec['service_banani'], format2)
            t_service_banani = t_service_banani + rec['service_banani']
            sheet.write(row, col + 5, rec['total'], format2)
            t_total_sale = t_total_sale + rec['total']
            sheet.write(row, col + 6, rec['target_amt'], format2)
            t_target_amt = t_target_amt + rec['target_amt']
            sheet.write(row, col + 7, rec['diff_amt'], format2)
            t_diff_amt = t_diff_amt + rec['diff_amt']
            sheet.write(row, col + 8, rec['achieve_perc'], format2)
            t_achieve_perc = t_achieve_perc + rec['achieve_perc']
            sheet.write(row, col + 9, rec['cash_amt'], format2)
            t_cash_amt = t_cash_amt + rec['cash_amt']
            sheet.write(row, col + 10, rec['bank_amt'], format2)
            t_bank_amt = t_bank_amt + rec['bank_amt']
            sheet.write(row, col + 11, rec['total_collec'], format2)
            t_total_collec = t_total_collec + rec['total_collec']
            rec_amt = rec_amt + rec['rec_amt']
            sheet.write(row, col + 12, rec_amt, format2)
            t_rec_amt = rec_amt
            sheet.write(row, col + 13, rec['service'], format2)
            t_service = t_service + rec['service']
            sheet.write(row, col + 14, rec['service_exec'], format2)
            t_service_exec = t_service_exec + rec['service_exec']
            row = row + 1

        final_row = row
        final_col = 0
        sheet.write(final_row, final_col, 'Total', format3)
        sheet.write(final_row, final_col + 1, t_sale_banani, format2)
        sheet.write(final_row, final_col + 2, t_sale_factory, format2)
        sheet.write(final_row, final_col + 3, t_sale_mirpur, format2)
        sheet.write(final_row, final_col + 4, t_service_banani, format2)
        sheet.write(final_row, final_col + 5, t_total_sale, format2)
        sheet.write(final_row, final_col + 6, t_target_amt, format2)
        sheet.write(final_row, final_col + 7, t_diff_amt, format2)
        sheet.write(final_row, final_col + 8, t_achieve_perc, format2)
        sheet.write(final_row, final_col + 9, t_cash_amt, format2)
        sheet.write(final_row, final_col + 10, t_bank_amt, format2)
        sheet.write(final_row, final_col + 11, t_total_collec, format2)
        sheet.write(final_row, final_col + 12, t_rec_amt, format2)
        sheet.write(final_row, final_col + 13, t_service, format2)
        sheet.write(final_row, final_col + 14, t_service_exec, format2)


        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'excel_file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Team Target Achievement Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=team.target.achievement.report.wizard&field=excel_file_data&id=%s&filename=%s' % (
            self.id, file_name),
            'target': 'self',
        }

    def team_target_achievement_report_sql(self, year, month, account_id):
        m = int(month)
        y = int(year)
        ndays = monthrange(y, m)[1]
        from_date = date(y, m, 1)
        to_date = date(y, m, ndays)

        accountFilter = ""

        if account_id:
            accountFilter = "AND account_id = %s" % account_id
        target_amt_sql = """
                    SELECT COALESCE(SUM(team_target_amt), 0) AS target_amt FROM salesperson_target
                    WHERE year='%s' and month='%s'
                    """%(self.year, self.month)
        self.env.cr.execute(target_amt_sql)
        target_amt = self.env.cr.dictfetchone()

        service_module_obj = self.env['ir.module.module'].sudo().search([('name', '=', 'service_ogroni_gdl'), ('state', '=', 'installed')], limit=1)

        if service_module_obj:
            data_sql = """
                        CREATE EXTENSION IF NOT EXISTS tablefunc;
                        SELECT TO_CHAR(final_view.tr_date, 'DD-Mon-YYYY') AS tr_date, SUM(sales_banani) AS sales_banani, SUM(sales_mirpur) AS sales_mirpur, SUM(sales_factory) AS sales_factory, 
                        SUM(service_banani) AS service_banani, SUM(total) AS total, SUM(target_amt) AS target_amt, SUM(diff_amt) AS diff_amt, 
                        SUM(achieve_perc) AS achieve_perc, SUM(cash_amt) AS cash_amt, SUM(bank_amt) AS bank_amt, SUM(total_collec) AS total_collec, 
                        SUM(rec_amt) AS rec_amt, SUM(service) AS service, SUM(service_exec) AS service_exec
                        FROM(
                            SELECT tr_date AS tr_date, sales_banani AS sales_banani, sales_mirpur AS sales_mirpur, sales_factory AS sales_factory, 
                            service_banani AS service_banani, total AS total, target_amt AS target_amt, diff_amt AS diff_amt, achieve_perc AS achieve_perc, 
                            cash_amt AS cash_amt, bank_amt AS bank_amt, total_collec AS total_collec, 0 AS rec_amt, 0 AS service, 0 AS service_exec
                            FROM(
                                SELECT m_tbl1.tr_date as tr_date, COALESCE(m_tbl2.sales_banani, 0) AS sales_banani, COALESCE(m_tbl2.sales_mirpur, 0) AS sales_mirpur, COALESCE(m_tbl2.sales_factory, 0) AS sales_factory, COALESCE(m_tbl2.service_banani, 0) AS service_banani, COALESCE(m_tbl2.total, 0) AS total, COALESCE(m_tbl1.target_amt, 0) AS target_amt, COALESCE((m_tbl1.target_amt-m_tbl2.total), 0) AS diff_amt, COALESCE(((m_tbl2.total/NULLIF(m_tbl1.target_amt, 0))*100), 0) AS achieve_perc, COALESCE(m_tbl2.cash_amt, 0) AS cash_amt, COALESCE(m_tbl2.bank_amt, 0) AS bank_amt, COALESCE(m_tbl2.cash_amt+m_tbl2.bank_amt, 0) AS total_collec
                                FROM (
                                    SELECT tr_date::DATE, '%s'::FLOAT AS target_amt
                                        FROM generate_series(
                                          '%s'::DATE,
                                          '%s'::DATE,
                                          '1 day'::INTERVAL
                                        ) tr_date
                                    ) m_tbl1
                                    LEFT JOIN (
                                    SELECT tr_date, SUM(sales_banani) AS sales_banani, SUM(sales_mirpur) AS sales_mirpur, 
                                    SUM(sales_factory) AS sales_factory, SUM(service_banani) AS service_banani, SUM(total) AS total, SUM(cash_amt) AS cash_amt, 
                                    SUM(bank_amt) AS bank_amt
                                    FROM(
                                        SELECT *, 0 AS cash_amt, 0 AS bank_amt FROM crosstab( 
                                        $$SELECT tr_date,
                                            COALESCE(team, 'total') AS team,
                                            amount
                                        FROM (
                                            SELECT
                                                DATE(amv.date) AS tr_date,
                                                ctm.name::TEXT AS team, 
                                                COALESCE(SUM(amount_total_signed), 0)::FLOAT AS amount 
                                            FROM account_move AS amv
                                            JOIN crm_team AS ctm ON amv.team_id = ctm.id
                                            WHERE DATE(amv.date) BETWEEN '%s' AND '%s'
                                            AND amv.state = 'posted'
                                            AND amv.type in ('out_invoice','out_refund')
                                            GROUP BY DATE(amv.date), ROLLUP(ctm.name)
                                        ) sub 
                                        ORDER BY 1$$ ,
                                            $$SELECT UNNEST('{total, Sales- Banani, Sales- Mirpur, Sales- Factory, Service- Banani}'::TEXT[])$$)
                                            AS ct (
                                                tr_date DATE, total FLOAT, sales_banani FLOAT, sales_mirpur FLOAT, sales_factory FLOAT, service_banani FLOAT
                                            )
                                        UNION ALL
                                            SELECT payment_date AS tr_date,0 AS total, 0 AS sales_banani, 0 AS sales_mirpur, 0 AS sales_factory, 
                                            0 AS service_banani, SUM(COALESCE(cash_net_amt,0)) AS cash_amt, SUM(COALESCE(bank_net_amt, 0)) AS bank_amt
                                            FROM(
                                                SELECT pd AS payment_date, cash_amt AS cash_net_amt, 0 AS bank_net_amt
                                                FROM(
                                                    SELECT acc_p.payment_date AS pd,
                                                    SUM(CASE WHEN acc_j.type = 'cash' THEN COALESCE(amount, 0) ELSE 0 END) AS cash_amt
                                                    FROM account_payment AS acc_p
                                                    LEFT JOIN account_journal AS acc_j
                                                    ON acc_p.journal_id = acc_j.id
                                                    WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
                                                    AND acc_p.payment_date BETWEEN '%s' AND '%s'
                                                    AND acc_j.type='cash'
                                                    GROUP BY acc_p.payment_date
                                                    ORDER BY acc_p.payment_date
                                                ) tbl1
                                            UNION ALL
                                                SELECT pd AS payment_date, 0 AS cash_net_amt, bank_amt AS bank_net_amt
                                                FROM(
                                                    SELECT acc_p.payment_date AS pd,
                                                    SUM(CASE WHEN acc_j.type = 'bank' THEN COALESCE(amount, 0) ELSE 0 END) AS bank_amt
                                                    FROM account_payment AS acc_p
                                                    LEFT JOIN account_journal AS acc_j
                                                    ON acc_p.journal_id = acc_j.id
                                                    WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
                                                    AND acc_p.payment_date BETWEEN '%s' AND '%s'
                                                    AND acc_j.type='bank'
                                                    GROUP BY acc_p.payment_date
                                                    ORDER BY acc_p.payment_date
                                                ) tbl2
                                                ) tbl3
                                                GROUP BY payment_date
                                        ) view1
                                        GROUP BY tr_date
                                        ORDER BY tr_date 
                                ) m_tbl2 ON m_tbl1.tr_date = m_tbl2.tr_date
                            ) sub_view1
                        
                            UNION ALL
                        
                            SELECT tr_date, 0 AS sales_banani, 0 AS sales_mirpur, 0 AS sales_factory, 0 AS service_banani, 0 AS total, 0 AS target_amt, 
                            0 AS diff_amt, 0 AS achieve_perc, 0 AS cash_amt, 0 AS bank_amt, 0 AS total_collec, rec_amt AS rec_amt, service AS service, 
                            service_exec AS service_exec
                            FROM(
                                SELECT tr_date, SUM(rec_amt) AS rec_amt, SUM(service) AS service, SUM(service_exec) AS service_exec
                                FROM(
                                    SELECT tr_date, rec_amt, 0 AS service, 0 AS service_exec
                                    FROM(
                                        SELECT date AS tr_date, SUM(balance) AS rec_amt
                                        FROM account_move_line 
                                        WHERE date BETWEEN '%s' AND '%s' %s
                                        AND parent_state='posted'
                                        GROUP BY date
                                        ORDER BY date
                                    ) rec_tbl
                                    UNION ALL
                                    SELECT tr_date, 0 AS rec_amt, service, service_exec
                                    FROM(
                                        SELECT tr_date, SUM(service) AS service, SUM(service_exec) AS service_exec
                                        FROM(
                                            SELECT service_date as tr_date, 
                                            CASE WHEN state = 'pending' THEN COALESCE(COUNT(id), 0) ELSE 0 END AS service,
                                            CASE WHEN state = 'done' THEN COALESCE(COUNT(id), 0) ELSE 0 END AS service_exec
                                            FROM service_schedule 
                                            WHERE service_date BETWEEN '%s' AND '%s'
                                            AND state in ('pending', 'done')
                                            GROUP BY service_date, state
                                            ORDER BY service_date
                                            ) tbl 
                                        GROUP BY tr_date
                                        ORDER BY tr_date
                                    ) serv_tbl
                                ) child_tbl
                                GROUP BY tr_date
                                ORDER BY tr_date
                            ) sub_view2
                        ) final_view
                        GROUP BY tr_date
                        ORDER BY tr_date
                        """ % (target_amt['target_amt'], from_date, to_date, from_date, to_date, from_date, to_date, from_date, to_date, from_date, to_date, accountFilter, from_date, to_date)
        else:
            data_sql = """
                        CREATE EXTENSION IF NOT EXISTS tablefunc;
                        SELECT TO_CHAR(final_view.tr_date, 'DD-Mon-YYYY') AS tr_date, SUM(sales_banani) AS sales_banani, SUM(sales_mirpur) AS sales_mirpur, SUM(sales_factory) AS sales_factory, 
                        SUM(service_banani) AS service_banani, SUM(total) AS total, SUM(target_amt) AS target_amt, SUM(diff_amt) AS diff_amt, 
                        SUM(achieve_perc) AS achieve_perc, SUM(cash_amt) AS cash_amt, SUM(bank_amt) AS bank_amt, SUM(total_collec) AS total_collec, 
                        SUM(rec_amt) AS rec_amt, SUM(service) AS service, SUM(service_exec) AS service_exec
                        FROM(
                            SELECT tr_date AS tr_date, sales_banani AS sales_banani, sales_mirpur AS sales_mirpur, sales_factory AS sales_factory, 
                            service_banani AS service_banani, total AS total, target_amt AS target_amt, diff_amt AS diff_amt, achieve_perc AS achieve_perc, 
                            cash_amt AS cash_amt, bank_amt AS bank_amt, total_collec AS total_collec, 0 AS rec_amt, 0 AS service, 0 AS service_exec
                            FROM(
                                SELECT m_tbl1.tr_date as tr_date, COALESCE(m_tbl2.sales_banani, 0) AS sales_banani, COALESCE(m_tbl2.sales_mirpur, 0) AS sales_mirpur, COALESCE(m_tbl2.sales_factory, 0) AS sales_factory, COALESCE(m_tbl2.service_banani, 0) AS service_banani, COALESCE(m_tbl2.total, 0) AS total, COALESCE(m_tbl1.target_amt, 0) AS target_amt, COALESCE((m_tbl1.target_amt-m_tbl2.total), 0) AS diff_amt, COALESCE(((m_tbl2.total/NULLIF(m_tbl1.target_amt, 0))*100), 0) AS achieve_perc, COALESCE(m_tbl2.cash_amt, 0) AS cash_amt, COALESCE(m_tbl2.bank_amt, 0) AS bank_amt, COALESCE(m_tbl2.cash_amt+m_tbl2.bank_amt, 0) AS total_collec
                                FROM (
                                    SELECT tr_date::DATE, '%s'::FLOAT AS target_amt
                                        FROM generate_series(
                                          '%s'::DATE,
                                          '%s'::DATE,
                                          '1 day'::INTERVAL
                                        ) tr_date
                                    ) m_tbl1
                                    LEFT JOIN (
                                    SELECT tr_date, SUM(sales_banani) AS sales_banani, SUM(sales_mirpur) AS sales_mirpur, 
                                    SUM(sales_factory) AS sales_factory, SUM(service_banani) AS service_banani, SUM(total) AS total, SUM(cash_amt) AS cash_amt, 
                                    SUM(bank_amt) AS bank_amt
                                    FROM(
                                        SELECT *, 0 AS cash_amt, 0 AS bank_amt FROM crosstab( 
                                        $$SELECT tr_date,
                                            COALESCE(team, 'total') AS team,
                                            amount
                                        FROM (
                                            SELECT
                                                DATE(amv.date) AS tr_date,
                                                ctm.name::TEXT AS team, 
                                                COALESCE(SUM(amount_total_signed), 0)::FLOAT AS amount 
                                            FROM account_move AS amv
                                            JOIN crm_team AS ctm ON amv.team_id = ctm.id
                                            WHERE DATE(amv.date) BETWEEN '%s' AND '%s'
                                            AND amv.state = 'posted'
                                            AND amv.type in ('out_invoice','out_refund')
                                            GROUP BY DATE(amv.date), ROLLUP(ctm.name)
                                        ) sub 
                                        ORDER BY 1$$ ,
                                            $$SELECT UNNEST('{total, Sales- Banani, Sales- Mirpur, Sales- Factory, Service- Banani}'::TEXT[])$$)
                                            AS ct (
                                                tr_date DATE, total FLOAT, sales_banani FLOAT, sales_mirpur FLOAT, sales_factory FLOAT, service_banani FLOAT
                                            )
                                        UNION ALL
                                            SELECT payment_date AS tr_date,0 AS total, 0 AS sales_banani, 0 AS sales_mirpur, 0 AS sales_factory, 
                                            0 AS service_banani, SUM(COALESCE(cash_net_amt,0)) AS cash_amt, SUM(COALESCE(bank_net_amt, 0)) AS bank_amt
                                            FROM(
                                                SELECT pd AS payment_date, cash_amt AS cash_net_amt, 0 AS bank_net_amt
                                                FROM(
                                                    SELECT acc_p.payment_date AS pd,
                                                    SUM(CASE WHEN acc_j.type = 'cash' THEN COALESCE(amount, 0) ELSE 0 END) AS cash_amt
                                                    FROM account_payment AS acc_p
                                                    LEFT JOIN account_journal AS acc_j
                                                    ON acc_p.journal_id = acc_j.id
                                                    WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
                                                    AND acc_p.payment_date BETWEEN '%s' AND '%s'
                                                    AND acc_j.type='cash'
                                                    GROUP BY acc_p.payment_date
                                                    ORDER BY acc_p.payment_date
                                                ) tbl1
                                            UNION ALL
                                                SELECT pd AS payment_date, 0 AS cash_net_amt, bank_amt AS bank_net_amt
                                                FROM(
                                                    SELECT acc_p.payment_date AS pd,
                                                    SUM(CASE WHEN acc_j.type = 'bank' THEN COALESCE(amount, 0) ELSE 0 END) AS bank_amt
                                                    FROM account_payment AS acc_p
                                                    LEFT JOIN account_journal AS acc_j
                                                    ON acc_p.journal_id = acc_j.id
                                                    WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
                                                    AND acc_p.payment_date BETWEEN '%s' AND '%s'
                                                    AND acc_j.type='bank'
                                                    GROUP BY acc_p.payment_date
                                                    ORDER BY acc_p.payment_date
                                                ) tbl2
                                                ) tbl3
                                                GROUP BY payment_date
                                        ) view1
                                        GROUP BY tr_date
                                        ORDER BY tr_date 
                                ) m_tbl2 ON m_tbl1.tr_date = m_tbl2.tr_date
                            ) sub_view1

                            UNION ALL

                            SELECT tr_date, 0 AS sales_banani, 0 AS sales_mirpur, 0 AS sales_factory, 0 AS service_banani, 0 AS total, 0 AS target_amt, 
                            0 AS diff_amt, 0 AS achieve_perc, 0 AS cash_amt, 0 AS bank_amt, 0 AS total_collec, rec_amt AS rec_amt, service AS service, 
                            service_exec AS service_exec
                            FROM(
                                SELECT tr_date, SUM(rec_amt) AS rec_amt, SUM(service) AS service, SUM(service_exec) AS service_exec
                                FROM(
                                    SELECT tr_date, rec_amt, 0 AS service, 0 AS service_exec
                                    FROM(
                                        SELECT date AS tr_date, SUM(balance) AS rec_amt
                                        FROM account_move_line 
                                        WHERE date BETWEEN '%s' AND '%s' %s
                                        AND parent_state='posted'
                                        GROUP BY date
                                        ORDER BY date
                                    ) rec_tbl
                                ) child_tbl
                                GROUP BY tr_date
                                ORDER BY tr_date
                            ) sub_view2
                        ) final_view
                        GROUP BY tr_date
                        ORDER BY tr_date
                        """ % (target_amt['target_amt'], from_date, to_date, from_date, to_date, from_date, to_date, from_date, to_date, from_date, to_date, accountFilter)
        self.env.cr.execute(data_sql)
        data_rec = self.env.cr.dictfetchall()

        # data_sql = """
        #             CREATE EXTENSION IF NOT EXISTS tablefunc;
        #             SELECT TO_CHAR(m_tbl1.tr_date, 'DD-Mon-YYYY') as tr_date, COALESCE(m_tbl2.sales_banani, 0) AS sales_banani, COALESCE(m_tbl2.sales_mirpur, 0) AS sales_mirpur, COALESCE(m_tbl2.sales_factory, 0) AS sales_factory, COALESCE(m_tbl2.service_team_banani, 0) AS service_team_banani, COALESCE(m_tbl2.total, 0) AS total, COALESCE(m_tbl1.target_amt, 0) AS target_amt, COALESCE((m_tbl1.target_amt-m_tbl2.total), 0) AS diff_amt, COALESCE(((m_tbl2.total/NULLIF(m_tbl1.target_amt, 0))*100), 0) AS achieve_perc, COALESCE(m_tbl2.cash_amt, 0) AS cash_amt, COALESCE(m_tbl2.bank_amt, 0) AS bank_amt, COALESCE(m_tbl2.cash_amt+m_tbl2.bank_amt, 0) AS total_collec
        #             FROM (
        #                 SELECT tr_date::DATE, '{0}'::FLOAT AS target_amt
        #                     FROM generate_series(
        #                       '{1}'::DATE,
        #                       '{2}'::DATE,
        #                       '1 day'::INTERVAL
        #                     ) tr_date
        #                 ) m_tbl1
        #                 LEFT JOIN (
        #                 SELECT tr_date, SUM(sales_banani) AS sales_banani, SUM(sales_mirpur) AS sales_mirpur, SUM(sales_factory) AS sales_factory, SUM(service_team_banani) AS service_team_banani, SUM(total) AS total, SUM(cash_amt) AS cash_amt, SUM(bank_amt) AS bank_amt
        #                 FROM(
        #                     SELECT *, 0 AS cash_amt, 0 AS bank_amt FROM crosstab(
        #                     $$SELECT tr_date,
        #                         COALESCE(team, 'total') AS team,
        #                         amount
        #                     FROM (
        #                         SELECT
        #                             DATE(amv.date) AS tr_date,
        #                             ctm.name::TEXT AS team,
        #                             COALESCE(SUM(amount_total_signed), 0)::FLOAT AS amount
        #                         FROM account_move AS amv
        #                         JOIN crm_team AS ctm ON amv.team_id = ctm.id
        #                         WHERE DATE(amv.date) BETWEEN '{1}' AND '{2}'
        #                         AND amv.state = 'posted'
        #                         AND amv.type in ('out_invoice','out_refund')
        #                         GROUP BY DATE(amv.date), ROLLUP(ctm.name)
        #                     ) sub
        #                     ORDER BY 1$$ ,
        #                         $$SELECT UNNEST('{total, Sales- Banani, Sales- Mirpur, Sales- Factory, Service- Banani}'::TEXT[])$$)
        #                         AS ct (
        #                             tr_date DATE, total FLOAT, sales_banani FLOAT, sales_mirpur FLOAT, sales_factory FLOAT, service_team_banani FLOAT
        #                         )
        #                     UNION ALL
        #                         SELECT payment_date AS tr_date,0 AS total, 0 AS sales_banani, 0 AS sales_mirpur, 0 AS sales_factory, 0 AS service_team_banani, SUM(COALESCE(cash_net_amt,0)) AS cash_amt, SUM(COALESCE(bank_net_amt, 0)) AS bank_amt
        #                         FROM(
        #                             SELECT pd AS payment_date, cash_amt AS cash_net_amt, 0 AS bank_net_amt
        #                             FROM(
        #                                 SELECT acc_p.payment_date AS pd,
        #                                 SUM(CASE WHEN acc_j.type = 'cash' THEN COALESCE(amount, 0) ELSE 0 END) AS cash_amt
        #                                 FROM account_payment AS acc_p
        #                                 LEFT JOIN account_journal AS acc_j
        #                                 ON acc_p.journal_id = acc_j.id
        #                                 WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
        #                                 AND acc_p.payment_date BETWEEN '{1}' AND '{2}'
        #                                 AND acc_j.type='cash'
        #                                 GROUP BY acc_p.payment_date
        #                                 ORDER BY acc_p.payment_date
        #                             ) tbl1
        #                         UNION ALL
        #                             SELECT pd AS payment_date, 0 AS cash_net_amt, bank_amt AS bank_net_amt
        #                             FROM(
        #                                 SELECT acc_p.payment_date AS pd,
        #                                 SUM(CASE WHEN acc_j.type = 'bank' THEN COALESCE(amount, 0) ELSE 0 END) AS bank_amt
        #                                 FROM account_payment AS acc_p
        #                                 LEFT JOIN account_journal AS acc_j
        #                                 ON acc_p.journal_id = acc_j.id
        #                                 WHERE acc_p.state='posted' AND acc_p.partner_type='customer' AND acc_p.payment_type='inbound'
        #                                 AND acc_p.payment_date BETWEEN '{1}' AND '{2}'
        #                                 AND acc_j.type='bank'
        #                                 GROUP BY acc_p.payment_date
        #                                 ORDER BY acc_p.payment_date
        #                             ) tbl2
        #                             ) tbl3
        #                             GROUP BY payment_date
        #                     ) view1
        #                     GROUP BY tr_date
        #                     ORDER BY tr_date
        #             ) m_tbl2 ON m_tbl1.tr_date = m_tbl2.tr_date
        #             """.format(target_amt['target_amt'], from_date, to_date)
        op_balance_sql = """
                        SELECT SUM(balance) AS op_balance FROM account_move_line 
                        WHERE date < '{0}' AND parent_state='posted' AND account_internal_type='receivable' {1}
                        """.format(from_date, accountFilter)

        self.env.cr.execute(op_balance_sql)
        op_balance_data = self.env.cr.fetchone()

        op_balance = 0

        if op_balance_data[0] != None:
            op_balance = op_balance_data[0]

        data = {
            'model': "team.target.achievement.report.wizard",
            'form': self.read()[0],
            'csr': data_rec,
            'op_balance': op_balance,
            'year': self.year,
            'month': dict(self._fields['month'].selection).get(self.month),
        }
        return data


# class TargetAchievementReportXlsx(models.AbstractModel):
#     _name = 'report.custom_salesperson_target.target_achievement_report_xlsx'
#     _inherit = 'report.report_xlsx.abstract'
#     _description = "Target Achievement Report Xlsx"
#
#     def generate_xlsx_report(self, workbook, data, line):
#         format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
#         format0.set_align('center')
#         format0.set_border()
#         format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
#         format1.set_align('center')
#         format1.set_text_wrap()
#         format1.set_border()
#         format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
#         format2.set_align('center')
#         format2.set_border()
#         format3 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
#         format3.set_border()
#
#         sheet = workbook.add_worksheet('{0} Sales Report-{1}'.format(data['month'], data['year']))
#
#         sheet.merge_range(0, 0, 1, 14, '{0} Sales Report-{1}'.format(data['month'], data['year']), format0)
#         sheet.write(2, 0, 'Date', format1)
#         sheet.write(2, 1, 'Sales Banani', format1)
#         sheet.write(2, 2, 'Sales Factory', format1)
#         sheet.write(2, 3, 'Sales Mirpur', format1)
#         sheet.write(2, 4, 'Service Banani', format1)
#         sheet.write(2, 5, 'Total Sales', format1)
#         sheet.write(2, 6, 'Budgeted Amount', format1)
#         sheet.write(2, 7, 'Budgeted Variance', format1)
#         sheet.write(2, 8, 'Achieved Percentage', format1)
#         sheet.write(2, 9, 'Cash Collection', format1)
#         sheet.write(2, 10, 'Bank Received', format1)
#         sheet.write(2, 11, 'Total Collection', format1)
#         sheet.write(2, 12, 'Accounts Receivable Position', format1)
#         sheet.write(2, 13, 'Service Schedule', format1)
#         sheet.write(2, 14, 'Service Executed', format1)
#
#         t_sale_banani = 0
#         t_sale_factory = 0
#         t_sale_mirpur = 0
#         t_service_banani = 0
#         t_total_sale = 0
#         t_target_amt = 0
#         t_diff_amt = 0
#         t_achieve_perc = 0
#         t_cash_amt = 0
#         t_bank_amt = 0
#         t_total_collec = 0
#         t_rec_amt = 0
#         t_service = 0
#         t_service_exec = 0
#
#         rec_amt = data['op_balance']
#
#         row = 3
#         col = 0
#         for rec in data['csr']:
#             sheet.write(row, col, rec['tr_date'], format2)
#             sheet.write(row, col+1, rec['sales_banani'], format2)
#             t_sale_banani = t_sale_banani + rec['sales_banani']
#             sheet.write(row, col+2, rec['sales_factory'], format2)
#             t_sale_factory = t_sale_factory + rec['sales_factory']
#             sheet.write(row, col+3, rec['sales_mirpur'], format2)
#             t_sale_mirpur = t_sale_mirpur + rec['sales_mirpur']
#             sheet.write(row, col+4, rec['service_banani'], format2)
#             t_service_banani = t_service_banani + rec['service_banani']
#             sheet.write(row, col+5, rec['total'], format2)
#             t_total_sale = t_total_sale + rec['total']
#             sheet.write(row, col+6, rec['target_amt'], format2)
#             t_target_amt = t_target_amt + rec['target_amt']
#             sheet.write(row, col+7, rec['diff_amt'], format2)
#             t_diff_amt = t_diff_amt + rec['diff_amt']
#             sheet.write(row, col+8, rec['achieve_perc'], format2)
#             t_achieve_perc = t_achieve_perc + rec['achieve_perc']
#             sheet.write(row, col+9, rec['cash_amt'], format2)
#             t_cash_amt = t_cash_amt + rec['cash_amt']
#             sheet.write(row, col+10, rec['bank_amt'], format2)
#             t_bank_amt = t_bank_amt + rec['bank_amt']
#             sheet.write(row, col+11, rec['total_collec'], format2)
#             t_total_collec = t_total_collec + rec['total_collec']
#             rec_amt = rec_amt + rec['rec_amt']
#             sheet.write(row, col+12, rec_amt, format2)
#             t_rec_amt = rec_amt
#             sheet.write(row, col+13, rec['service'], format2)
#             t_service = t_service + rec['service']
#             sheet.write(row, col+14, rec['service_exec'], format2)
#             t_service_exec = t_service_exec + rec['service_exec']
#             row = row + 1
#
#         final_row = row
#         final_col = 0
#         sheet.write(final_row, final_col, 'Total', format3)
#         sheet.write(final_row, final_col + 1, t_sale_banani, format2)
#         sheet.write(final_row, final_col + 2, t_sale_factory, format2)
#         sheet.write(final_row, final_col + 3, t_sale_mirpur, format2)
#         sheet.write(final_row, final_col + 4, t_service_banani, format2)
#         sheet.write(final_row, final_col + 5, t_total_sale, format2)
#         sheet.write(final_row, final_col + 6, t_target_amt, format2)
#         sheet.write(final_row, final_col + 7, t_diff_amt, format2)
#         sheet.write(final_row, final_col + 8, t_achieve_perc, format2)
#         sheet.write(final_row, final_col + 9, t_cash_amt, format2)
#         sheet.write(final_row, final_col + 10, t_bank_amt, format2)
#         sheet.write(final_row, final_col + 11, t_total_collec, format2)
#         sheet.write(final_row, final_col + 12, t_rec_amt, format2)
#         sheet.write(final_row, final_col + 13, t_service, format2)
#         sheet.write(final_row, final_col + 14, t_service_exec, format2)
