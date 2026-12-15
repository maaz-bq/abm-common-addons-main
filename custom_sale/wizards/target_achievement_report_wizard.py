from odoo import fields, models
import datetime


class TargetAchievementWizard(models.TransientModel):
    _name = "target.achievement.report.wizard"
    _description = "Target Achievement Report Wizard"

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

    user_id = fields.Many2one('res.users', string='Salesperson')

    def target_achievement_report_pdf(self):
        # get data from sql
        data = self.target_achievement_report_sql()

        return self.env.ref('custom_sale.target_achievement_report_id').with_context(
            landscape=True).report_action(self, data=data)

    def target_achievement_report_sql(self):
        filterStr = ""
        if self.user_id:
            filterStr = "and invoice_user_id = %s" % self.user_id.id

        data_sql = """
                    SELECT st.user_id, st.target_amt,
                        sum(CASE
                            WHEN amv.type = 'out_invoice' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0
                        END) AS sales_amount,
                        sum(CASE
                            WHEN amv.type = 'out_refund' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0
                        END) AS refund_amount
                    FROM salesman_target as st
                    LEFT JOIN account_move as amv
                    ON st.user_id = amv.invoice_user_id
                    WHERE
                        amv.state = 'posted'
                        and amv.type in ('out_invoice', 'out_refund') 
                        and (SELECT EXTRACT(YEAR FROM (amv.date)) = %s)
                        and (SELECT EXTRACT(MONTH FROM (amv.date)) = %s)
                        and st.year = '%s'
                        and st.month = '%s'
                        %s
                    GROUP BY st.user_id, amv.invoice_user_id, st.target_amt
                    ORDER BY amv.invoice_user_id asc
                    """ % (self.year, self.month, self.year, self.month, filterStr)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data_list = []

        for d in data_res:
            vals = {
                'salesperson': (self.env['salesman.target'].sudo().search([("user_id", "=", d['user_id'])], limit=1)).user_id.name,
                'target_amount': d['target_amt'],
                'sales_amount': d['sales_amount'],
                'refund_amount': (-1) * d['refund_amount'],
                'achieved_amount': d['sales_amount'] + d['refund_amount'],
                'gain_percent': round((((d['sales_amount'] + d['refund_amount'])/d['target_amt']) * 100), 2)
            }
            data_list.append(vals)

        data = {
            'model': "target.achievement.report.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'year': self.year,
            'month': dict(self._fields['month'].selection).get(self.month),
        }
        return data
