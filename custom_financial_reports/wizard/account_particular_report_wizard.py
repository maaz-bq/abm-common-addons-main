from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError

from datetime import datetime, timedelta
import calendar
from dateutil.relativedelta import relativedelta


class AccParticularReportWizard(models.TransientModel):
    _name = "acc.particular.report.wizard"
    _description = "Account Particular Report Wizard"

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    type = fields.Selection([
        ('BL', 'Balance Sheet'),
        ('CF', 'Cash Flow'),
        ('EQ', 'Equity'),
        ('PL', 'Profit & Loss'),
    ], string='Report Type')
    currency = fields.Selection([
        ('bdt', 'BDT'),
        ('usd', 'USD'),
    ], string='Currency', default='bdt')
    rate = fields.Float(string='Rate', default=1.00)

    is_cmp = fields.Boolean(string='Enable Comparison')
    include_notes = fields.Boolean(string='Include Notes')
    include_op_balance = fields.Boolean(string='Include Opening Balance', default=True)

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')

    cmp_start_date = fields.Date(string='Start Date')
    cmp_end_date = fields.Date(string='End Date')

    @api.constrains('start_date', 'end_date', 'cmp_start_date', 'cmp_end_date')
    def date_constrains(self):
        if self.start_date > self.end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))
        if self.cmp_start_date > self.cmp_end_date:
            raise ValidationError(_('Compared start date cannot be greater than the compared end date.'))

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

    @api.onchange('currency', 'type')
    def _onchange_currency(self):
        if self.currency == 'usd':
            particular_obj = self.env['acc.particular'].search([('type', '=', self.type), ('active', '=', True)], limit=1)
            if particular_obj:
                return {'value': {'rate': particular_obj.usd_rate}}
        else:
            return {'value': {'rate': 1.00}}

    # def action_xlsx(self):
    #     raise UserError(_('Excel version is coming soon.'))

    def action_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        cmp_start_date = self.cmp_start_date
        cmp_end_date = self.cmp_end_date
        type = self.type
        is_cmp = self.is_cmp
        rate = self.rate
        currency = self.currency

        # get data from sql
        #data = self.data_sql(type, start_date, end_date, cmp_start_date, cmp_end_date, is_cmp, rate, currency)
        data = {
            'ftr_id': self.id,
            'type': type,
            'start_date': start_date,
            'end_date': end_date,
            'cmp_start_date': cmp_start_date,
            'cmp_end_date': cmp_end_date,
            'is_cmp': is_cmp,
            'rate': rate,
            'currency': currency
        }

        if type == 'BL':
            return self.env.ref('custom_financial_reports.acc_particular_report_tmpl_bs_pdf').with_context(landscape=False).report_action(self, data=data)    

        return self.env.ref('custom_financial_reports.acc_particular_report_tmpl_pdf').with_context(landscape=False).report_action(self, data=data)

    def action_pdf_back(self):
        start_date = self.start_date
        end_date = self.end_date
        cmp_start_date = self.cmp_start_date
        cmp_end_date = self.cmp_end_date
        type = self.type
        is_cmp = self.is_cmp
        rate = self.rate
        currency = self.currency

        # get data from sql
        data = self.data_sql(type, start_date, end_date, cmp_start_date, cmp_end_date, is_cmp, rate, currency)

        return self.env.ref(
            'custom_financial_reports.acc_particular_report_tmpl_pdf').with_context(landscape=False).report_action(self, data=data)


    def action_html(self):
        start_date = self.start_date
        end_date = self.end_date
        cmp_start_date = self.cmp_start_date
        cmp_end_date = self.cmp_end_date
        type = self.type
        is_cmp = self.is_cmp
        rate = self.rate
        currency = self.currency

        # get data from sql
        data = self.data_sql(type, start_date, end_date, cmp_start_date, cmp_end_date, is_cmp, rate, currency)

        return self.env.ref(
            'custom_financial_reports.acc_particular_report_tmpl_html').with_context(landscape=False).report_action(self,
                                                                                                                   data=data)

    def data_sql(self, type, start_date, end_date, cmp_start_date, cmp_end_date, is_cmp, rate, currency):
        cmp_select_filter = ""
        cmp_filter = ""
        type_domain = ()
        type_filter = ""

        if type in ('PL', 'CF'):
            type_domain = (type,)
            type_filter = "AND acp.type = '%s'" % type
        else:
            type_domain = ('BL', 'PL')
            type_filter = "AND acp.type in {0}".format(type_domain)

        acc_particular_obj = self.env['acc.particular'].search([('type', 'in', type_domain), ('active', '=', True)])

        line_rows = self.env['acc.particular.line'].search(
            [('acc_particular_id.type', 'in', type_domain), ('acc_particular_id.active', '=', True)])

        pl_list = {'PL01', 'PL02', 'PL03', 'PL04', 'PL05', 'PL11', 'PL12', 'PL21', 'PL22', 'PL31'}

        cf_list = {'CF01',  'CF02',  'CF03',  'CF04',  'CF05',  'CF06',  'CF11',  'CF12',  'CF16',  'CF17',  'CF18',  'CF26',  'CF27',  'CF28',  'CF29',  'CF36'}

        data_dict = {}
        for row in line_rows:
            code = str(row.code)
            op_amt = 0
            amt = 0
            op_cmp_amt = 0
            cmp_amt = 0
            if row.value_type == 'fixed':
                if currency == 'bdt':
                    amt = row.fixed_amt
                    cmp_amt = row.fixed_cmp_amt
                else:
                    try:
                        amt = row.fixed_amt / rate
                        cmp_amt = row.fixed_cmp_amt / rate
                    except:
                        amt = 0
                        cmp_amt = 0
            data_dict[code] = {
                'name': row.name,
                'code': row.code,
                'notes': row.notes,
                'include_op': row.include_op_balance or False,
                'op_amt': op_amt,
                'amt': amt,
                'op_cmp_amt': op_cmp_amt,
                'cmp_amt': cmp_amt,
                'value_type': row.value_type
            }

        if is_cmp:
            cmp_select_filter = ", COALESCE(SUM(main_tbl.op_cmp_amt), 0) AS op_cmp_amt, COALESCE(SUM(main_tbl.cmp_amt), 0) AS cmp_amt"
            cmp_filter = ", COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0 END END END)/{2}, 0) AS op_cmp_amt, COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0 END END END)/{2}, 0) AS cmp_amt".format(
                cmp_start_date, cmp_end_date, rate)

        data_sql = """
                    SELECT acpl.name, acpl.code, acpl.notes,
                        COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                            END END END)/{4}, 0) AS op_amt,
                        COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                            CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                            END END END)/{4}, 0) AS amt
                        {2}
                    FROM acc_particular acp
                    LEFT JOIN acc_particular_line acpl ON acpl.acc_particular_id = acp.id
                    LEFT JOIN acc_particular_line_details acpld ON acpld.acc_particular_line_id = acpl.id
                    LEFT JOIN account_move_line amvl ON amvl.account_id = acpld.account_id
                    WHERE amvl.parent_state='posted' AND acp.active = 'True'
                    {3}
                    GROUP BY acpl.code, acpl.name, acpl.notes
                    ORDER BY acpl.code
                    """.format(start_date, end_date, cmp_filter, type_filter, rate)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        for rec in data_list:
            sql_code = rec['code']

            dict_value = data_dict[sql_code]
            if dict_value:
                dict_value['op_amt'] = rec['op_amt']
                dict_value['amt'] = rec['amt']
                if is_cmp:
                    dict_value['op_cmp_amt'] = rec['op_cmp_amt']
                    dict_value['cmp_amt'] = rec['cmp_amt']

        config_codes = set(data_dict.keys())

        report_list = set()

        if type == 'PL':
            report_list = pl_list
        elif type == 'CF':
            report_list = cf_list

        missing_codes = sorted(report_list.difference(config_codes))

        if missing_codes:
            raise UserError(_('%s code(s) missing in account particular configuration.') % ', '.join(missing_codes))

        z_view_rule = ''

        if len(acc_particular_obj) < 1:
            if acc_particular_obj.z_view_rule == 'dash':
                z_view_rule = '-'
        else:
            z_view_rule = '-'

        data_bl_detail_sql = ""
        data_pl_detail_sql = ""

        data_bl_detail_list = []
        data_pl_detail_list = []

        if type in ('BL'):
            data_bl_detail_sql = """
                            SELECT main_tbl.notes, main_tbl.name, main_tbl.p_code, main_tbl.include_op, CONCAT(coa.code, ' ', coa.name) AS acc_name, COALESCE(SUM(main_tbl.op_amt), 0) AS op_amt, COALESCE(SUM(main_tbl.amt), 0) AS amt {3}
                            FROM account_account coa
                            JOIN (
                                SELECT acpl.name AS name, acpl.code AS p_code, acpl.notes AS notes, COALESCE(acpl.include_op_balance, 'False') AS include_op, acpld.account_id AS account_id,
                                    COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                                        END END END)/{4}, 0) AS op_amt,
                                    COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                                        END END END)/{4}, 0) AS amt
                                    {2}
                                FROM acc_particular acp
                                LEFT JOIN acc_particular_line acpl ON acpl.acc_particular_id = acp.id
                                LEFT JOIN acc_particular_line_details acpld ON acpld.acc_particular_line_id = acpl.id
                                LEFT JOIN account_move_line amvl ON amvl.account_id = acpld.account_id
                                WHERE amvl.parent_state='posted' AND acp.active = 'True'
                                AND acp.type = 'BL'
                                GROUP BY acpl.name, acpl.code, acpl.notes, acpld.account_id, acpl.include_op_balance
                            ) main_tbl ON main_tbl.account_id = coa.id
                            GROUP BY main_tbl.notes, main_tbl.p_code, main_tbl.name, coa.code, coa.name, main_tbl.include_op
                            ORDER BY main_tbl.notes::TEXT, coa.name ASC
                        """.format(start_date, end_date, cmp_filter, cmp_select_filter, rate)
            self.env.cr.execute(data_bl_detail_sql)
            data_bl_detail_list = self.env.cr.dictfetchall()

        if type in ('BL', 'PL'):
            data_pl_detail_sql = """
                            SELECT main_tbl.notes, main_tbl.name, main_tbl.p_code, main_tbl.include_op, CONCAT(coa.code, ' ', coa.name) AS acc_name, COALESCE(SUM(main_tbl.op_amt), 0) AS op_amt, COALESCE(SUM(main_tbl.amt), 0) AS amt {3}
                            FROM account_account coa
                            JOIN (
                                SELECT acpl.name AS name, acpl.code AS p_code, acpl.notes AS notes, COALESCE(acpl.include_op_balance, 'False') AS include_op, acpld.account_id AS account_id,
                                    COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) < '{0}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                                        END END END)/{4}, 0) AS op_amt,
                                    COALESCE(SUM(CASE WHEN (acpld.amt_type = 'dr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.debit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'cr' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.credit, 0) ELSE
                                        CASE WHEN (acpld.amt_type = 'blnc' AND DATE(date) BETWEEN '{0}' AND '{1}') THEN COALESCE(acpld.sign::INT * amvl.balance, 0) ELSE 0
                                        END END END)/{4}, 0) AS amt
                                    {2}
                                FROM acc_particular acp
                                LEFT JOIN acc_particular_line acpl ON acpl.acc_particular_id = acp.id
                                LEFT JOIN acc_particular_line_details acpld ON acpld.acc_particular_line_id = acpl.id
                                LEFT JOIN account_move_line amvl ON amvl.account_id = acpld.account_id
                                
                                WHERE amvl.parent_state='posted' AND acp.active = 'True'
                                AND acp.type = 'PL'
                                GROUP BY acpl.name, acpl.code, acpl.notes, acpld.account_id, acpl.include_op_balance
                            ) main_tbl ON main_tbl.account_id = coa.id
                            GROUP BY main_tbl.notes, main_tbl.p_code, main_tbl.name, coa.code, coa.name, main_tbl.include_op
                            ORDER BY main_tbl.notes::TEXT, coa.name ASC
                        """.format(start_date, end_date, cmp_filter, cmp_select_filter, rate)
            self.env.cr.execute(data_pl_detail_sql)
            data_pl_detail_list = self.env.cr.dictfetchall()

        cleaned_bl_list = {}
        totals = {
            'current': {
                'assets': 0.0,
                'authorized_capital': 0.0,
                'equity_and_liabilities': 0.0
            },
            'compare': {
                'assets': 0.0,
                'authorized_capital': 0.0,
                'equity_and_liabilities': 0.0
            }
        }

        PARTICULAR_PARENT_MAP = {
            'BL0': {
                'type': 'assets',
                'name': 'Non Current Asset',
                'last': False
            },
            'BL1': {
                'type': 'assets',
                'name': 'Current Asset',
                'last': True
            },
            'BL2': {
                'type': 'equity_and_liabilities',
                'name': 'Authorized Capital',
                'last': False
            },
            'BL3': {
                'type': 'equity_and_liabilities',
                'name': 'Non Current Liabilities',
                'last': False
            },
            'BL4': {
                'type': 'equity_and_liabilities',
                'name': 'Current Liabilities',
                'last': True
            }
        }

        for data in data_bl_detail_list:
            code = PARTICULAR_PARENT_MAP[data['p_code'][:3]]

            # FIXED AMOUNT
            if data['p_code'][:3] == 'BL2':
                for fixed_data in data_dict:
                    fixed_data_code = fixed_data[:3]
                    fixed_data_obj = data_dict[fixed_data]
                    if fixed_data_code.startswith('BL') and fixed_data_obj['value_type'] == 'fixed':
                        if not cleaned_bl_list.get(PARTICULAR_PARENT_MAP[fixed_data_obj['code'][:3]]['name']):
                            cleaned_bl_list[PARTICULAR_PARENT_MAP[fixed_data_obj['code'][:3]]['name']] = {
                                "parent": {
                                    "type": 'equity_and_liabilities',
                                    "name": 'Authorized Capital',
                                    'last': False
                                },
                                "total_amt": 0.0,
                                "total_op_amt": 0.0,
                                "total_cmp_amt": 0.0,
                                "total_op_cmp_amt": 0.0,
                                'line_objects': {}
                            }

                        fixed_parent_obj = cleaned_bl_list[PARTICULAR_PARENT_MAP[fixed_data_obj['code'][:3]]['name']]

                        # fixed_parent_obj['total_amt'] += fixed_data_obj['amt']
                        # fixed_parent_obj['total_op_amt'] += fixed_data_obj['op_amt']

                        # fixed_parent_obj['total_cmp_amt'] += fixed_data_obj['cmp_amt']
                        # fixed_parent_obj['total_op_cmp_amt'] += fixed_data_obj['op_cmp_amt']

                        fixed_parent_obj['line_objects'][fixed_data_obj['name']] = {
                            'name': fixed_data_obj['name'],
                            'notes': "",
                            'total_amt': fixed_data_obj['amt'],
                            'total_cmp_amt': fixed_data_obj['cmp_amt'],
                            'lines': []
                        }

            if not cleaned_bl_list.get(code['name']):
                cleaned_bl_list[code['name']] = {
                    'parent': code,
                    'total_amt': 0.0,
                    'total_op_amt': 0.0,
                    'total_cmp_amt': 0.0,
                    'total_op_cmp_amt': 0.0,
                    'line_objects': {}
                }

            if not cleaned_bl_list[code['name']]['line_objects'].get(data['name']):
                cleaned_bl_list[code['name']]['line_objects'][data['name']] = {
                    'name': data['name'],
                    'notes': data['notes'],
                    'total_amt': 0.0,
                    'total_cmp_amt': 0.0,
                    'lines': []
                }
            
            cleaned_bl_list[code['name']]['line_objects'][data['name']]['lines'].append(data)

            cleaned_bl_list[code['name']]['total_amt'] += data['amt']
            cleaned_bl_list[code['name']]['line_objects'][data['name']]['total_amt'] += data['amt']

            totals['current'][code['type']] += data['amt']

            if is_cmp:
                cleaned_bl_list[code['name']]['total_cmp_amt'] += data['cmp_amt']
                cleaned_bl_list[code['name']]['line_objects'][data['name']]['total_cmp_amt'] += data['cmp_amt']

                totals['compare'][code['type']] += data['cmp_amt']


            if self.include_op_balance:
                cleaned_bl_list[code['name']]['total_amt'] += data['op_amt']
                cleaned_bl_list[code['name']]['line_objects'][data['name']]['total_amt'] += data['op_amt']

                totals['current'][code['type']] += data['op_amt']

                if is_cmp:
                    cleaned_bl_list[code['name']]['total_cmp_amt'] += data['op_cmp_amt']
                    cleaned_bl_list[code['name']]['line_objects'][data['name']]['total_cmp_amt'] += data['op_cmp_amt']

                    totals['compare'][code['type']] += data['op_cmp_amt']

            cleaned_bl_list[code['name']]['total_op_amt'] += data['op_amt']
            if data.get('op_cmp_amt'):
                cleaned_bl_list[code['name']]['total_op_cmp_amt'] += data['op_cmp_amt']

        if type == "BL":
            # RETAINED EARNINGS and UN RECONCILED PROFIT
            retained_earnings = {
                'name': 'Retained Earnings',
                'notes': '13',
                'total_amt': 0.0,
                'total_op_amt': 0.0,
                'total_cmp_amt': 0.0,
                'lines': []
            }

            un_reconciled_profit = {
                'name': 'Un Reconciled Profit',
                'notes': '14',
                'total_amt': 0.0,
                'total_op_amt': 0.0,
                'total_cmp_amt': 0.0,
                'lines': []
            }

            PL_ADDITION = ('PL01', 'PL21')
            PL_SUBTRACTION = ('PL02', 'PL03', 'PL04', 'PL05', 'PL11', 'PL12', 'PL22', 'PL31')

            for particular in data_dict:
                if particular in PL_ADDITION:
                    un_reconciled_profit['total_amt'] += data_dict[particular]['amt']
                    retained_earnings['total_amt'] += data_dict[particular]['op_amt']

                if particular in PL_SUBTRACTION:
                    un_reconciled_profit['total_amt'] -= data_dict[particular]['amt']
                    retained_earnings['total_amt'] -= data_dict[particular]['op_amt']

            cleaned_bl_list['Authorized Capital']['total_amt'] += retained_earnings['total_amt']
            cleaned_bl_list['Authorized Capital']['total_amt'] += un_reconciled_profit['total_amt']

            totals['current']['equity_and_liabilities'] += retained_earnings['total_amt']
            totals['current']['equity_and_liabilities'] += un_reconciled_profit['total_amt']
            
            cleaned_bl_list['Authorized Capital']['line_objects'][retained_earnings['name']] = retained_earnings
            cleaned_bl_list['Authorized Capital']['line_objects'][un_reconciled_profit['name']] = un_reconciled_profit

        data = {
            'model': 'acc.particular.report.wizard',
            'form': self.read()[0],
            'csr': data_dict,
            'totals': totals,
            'data_bl_detail_list': data_bl_detail_list,
            'data_bl_clean_list': cleaned_bl_list,
            'data_pl_detail_list': data_pl_detail_list,
            'z_view_rule': z_view_rule,
            'currency': dict(self._fields['currency'].selection).get(self.currency)
        }

        return data
