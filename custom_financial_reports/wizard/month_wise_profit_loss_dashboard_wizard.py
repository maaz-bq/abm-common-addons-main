from odoo import models, fields, _
from datetime import datetime, date
from calendar import monthrange
from odoo.exceptions import UserError


class MonthWiseProfitLossDashboardWizard(models.TransientModel):
    _name = 'month.wise.profit.loss.dashboard.wizard'
    _description = "Month wise Profit & Loss Dashboard Wizard"

    def _get_year(self):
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

    year = fields.Selection(_get_year, string="Year", default=str(datetime.today().year), required=True)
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

    def action_generate(self):
        line_rows = self.env['acc.particular.line'].search(
            [('acc_particular_id.type', '=', 'PL'), ('acc_particular_id.active', '=', True)])

        pl_list = {'PL01', 'PL02', 'PL03', 'PL04', 'PL05', 'PL11', 'PL12', 'PL21', 'PL22', 'PL31'}

        data_dict = {}
        for row in line_rows:
            code = str(row.code)
            amt = 0
            if row.value_type == 'fixed':
                amt = row.fixed_amt
            data_dict[code] = {
                'name': row.name,
                'code': row.code,
                'amt': amt,
            }

        m = int(self.month)
        y = int(self.year)
        ndays = monthrange(y, m)[1]
        start_date = date(y, m, 1)
        end_date = date(y, m, ndays)

        data_sql = """
                    SELECT acpl.name, acpl.code,
                        COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                            END END END), 0) AS op_amt,
                        COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                            END END END), 0) AS amt
                    FROM acc_particular acp
                    LEFT JOIN acc_particular_line acpl ON acpl.acc_particular_id = acp.id
                    LEFT JOIN acc_particular_line_details acpld ON acpld.acc_particular_line_id = acpl.id
                    LEFT JOIN account_move_line amvl ON amvl.account_id = acpld.account_id
                    WHERE amvl.parent_state='posted' AND acp.active = 'True' AND acp.type = 'PL'
                    GROUP BY acpl.code, acpl.name
                    ORDER BY acpl.code
                    """.format(start_date, end_date)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        for rec in data_list:
            sql_code = rec['code']

            dict_value = data_dict[sql_code]
            if dict_value:
                dict_value['op_amt'] = rec['op_amt']
                dict_value['amt'] = rec['amt']

        config_codes = set(data_dict.keys())

        report_list = set()

        if type == 'PL':
            report_list = pl_list

        missing_codes = sorted(report_list.difference(config_codes))

        if missing_codes:
            raise UserError(_('%s code(s) missing in account particular configuration.') % ', '.join(missing_codes))

        pl01_amt = 0
        pl02_amt = 0
        pl03_amt = 0
        pl04_amt = 0
        pl05_amt = 0
        pl11_amt = 0
        pl12_amt = 0
        pl21_amt = 0
        pl22_amt = 0
        pl31_amt = 0

        for key, value in data_dict.items():
            if key == 'PL01':
                pl01_amt = value['amt']
            elif key == 'PL02':
                pl02_amt = value['amt']
            elif key == 'PL03':
                pl03_amt = value['amt']
            elif key == 'PL04':
                pl04_amt = value['amt']
            elif key == 'PL05':
                pl05_amt = value['amt']
            elif key == 'PL11':
                pl11_amt = value['amt']
            elif key == 'PL12':
                pl12_amt = value['amt']
            elif key == 'PL21':
                pl21_amt = value['amt']
            elif key == 'PL22':
                pl22_amt = value['amt']
            elif key == 'PL31':
                pl31_amt = value['amt']
            else:
                continue
        gross_prof_amt = pl01_amt - (pl02_amt + pl03_amt + pl04_amt + pl05_amt)

        op_exp_amt = pl11_amt + pl12_amt
        pl_from_op_amt = gross_prof_amt - op_exp_amt
        net_prof_b_tax_amt = pl_from_op_amt + pl21_amt - pl22_amt
        net_prof_a_tax_amt = net_prof_b_tax_amt - pl31_amt

        profit_loss_dashboard_obj = self.env['month.wise.profit.loss.dashboard'].search([('year', '=', self.year), ('month', '=', self.month)], limit=1)

        if profit_loss_dashboard_obj:
            if profit_loss_dashboard_obj.amount != net_prof_a_tax_amt:
                profit_loss_dashboard_obj.amount = net_prof_a_tax_amt
            else:
                pass
        else:
            self.env['month.wise.profit.loss.dashboard'].create({
                'year': self.year,
                'month': self.month,
                'amount': net_prof_a_tax_amt
            })
