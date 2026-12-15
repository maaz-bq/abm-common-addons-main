# -*- coding: utf-8 -*-
import base64
import calendar
from datetime import date
from io import BytesIO

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

REPORT_TITLE = 'Dealer Customer Wise Credit Limit , Due & Monthly Sales'
REPORT_FILE_NAME = 'Dealer Customer Wise Credit Limit Due and Monthly Sales'

MONTH_SELECTION = [
    ('1', 'January'),
    ('2', 'February'),
    ('3', 'March'),
    ('4', 'April'),
    ('5', 'May'),
    ('6', 'June'),
    ('7', 'July'),
    ('8', 'August'),
    ('9', 'September'),
    ('10', 'October'),
    ('11', 'November'),
    ('12', 'December'),
]

ZONE_LEVELS = [
    ('country', 'Country'),
    ('cluster', 'Cluster'),
    ('division', 'Sales Division'),
    ('region', 'Sales Region'),
    ('area', 'Sales Area'),
    ('territory', 'Sales Territory'),
    ('thana', 'Thana/Upazila'),
    ('market', 'Sales Market'),
]

ZONE_FIELD_MAP = {
    'country': 'country_id',
    'cluster': 'sale_cluster_id',
    'division': 'sale_division_id',
    'region': 'sale_region_id',
    'area': 'sale_area_id',
    'territory': 'sale_territory_id',
    'thana': 'thana_id',
    'market': 'sale_market_id',
}

_CREDIT_LIMIT_DUE_SQL = """
    SELECT rp.id AS partner_id,
           rp.name AS partner_name,
           COALESCE(rp.credit_amount, 0) AS credit_limit,
           COALESCE(sales_tbl.sales_debit, 0)
               - COALESCE(ret_tbl.sales_return, 0) AS net_sales
    FROM res_partner rp
    LEFT JOIN (
        SELECT amvl.partner_id,
               COALESCE(SUM(amvl.debit), 0) AS sales_debit
        FROM account_move_line amvl
        JOIN account_move amv ON amv.id = amvl.move_id
        JOIN account_journal acc_j ON acc_j.id = amvl.journal_id
        WHERE amvl.parent_state = 'posted'
          AND amvl.account_internal_type = 'receivable'
          AND acc_j.type = 'sale'
          AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
          {salesperson_filter_amv}
          {crm_team_filter_amv}
        GROUP BY amvl.partner_id
    ) sales_tbl ON sales_tbl.partner_id = rp.id
    LEFT JOIN (
        SELECT amv.partner_id,
               COALESCE(SUM(amv.amount_total), 0) AS sales_return
        FROM account_move amv
        WHERE amv.state = 'posted'
          AND amv.type = 'out_refund'
          AND DATE(amv.invoice_date) BETWEEN %(start_date)s AND %(end_date)s
          {salesperson_filter_amv}
          {crm_team_filter_amv}
        GROUP BY amv.partner_id
    ) ret_tbl ON ret_tbl.partner_id = rp.id
    WHERE rp.customer_rank > 0
      {partner_filter}
      {partner_type_filter}
      {zone_filter}
    ORDER BY net_sales DESC, rp.name
"""


class DealerCustomerWiseCreditLimitDueMonthlySalesWizard(models.TransientModel):
    _name = 'dealer.cust.credit.limit.due.monthly.wizard'
    _description = REPORT_TITLE

    file_data = fields.Binary(string='Dealer Customer Wise Credit Limit Due And Monthly Sales')

    year = fields.Integer(
        string='Year', required=True,
        default=lambda self: fields.Date.context_today(self).year)
    month_from = fields.Selection(
        MONTH_SELECTION, string='Month From', required=True,
        default=lambda self: str(fields.Date.context_today(self).month),
        help='First calendar month of the range; the period starts on its 1st.')
    month_to = fields.Selection(
        MONTH_SELECTION, string='Month To', required=True,
        default=lambda self: str(fields.Date.context_today(self).month),
        help='Last calendar month of the range; the period ends on its last day.')

    date_from = fields.Date(
        string='Date From', compute='_compute_dates', readonly=True,
        help='Real start date derived from Year / Month From.')
    date_to = fields.Date(
        string='Date To', compute='_compute_dates', readonly=True,
        help='Real end date derived from Year / Month To.')
    month_count = fields.Integer(
        string='Number of Months', compute='_compute_dates', readonly=True,
        help='Months in the selected range; Monthly Sales divides by it.')

    zone_level = fields.Selection(
        ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'dcdlm_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'dcdlm_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'dcdlm_division_rel', 'wizard_id', 'division_id',
        string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'dcdlm_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'dcdlm_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'dcdlm_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Territories')
    thana_ids = fields.Many2many(
        'district.thana', 'dcdlm_thana_rel', 'wizard_id', 'thana_id', string='Thanas/Upazilas')
    market_ids = fields.Many2many(
        'sale.market', 'dcdlm_market_rel', 'wizard_id', 'market_id', string='Sales Markets')

    partner_type = fields.Selection(
        selection=lambda self: self._partner_type_selection(), string='Customer Type')
    partner_id = fields.Many2one(
        'res.partner', string='Customer',
        domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    crm_team_id = fields.Many2one('crm.team', string='Sales Team')
    salesperson_id = fields.Many2one('res.users', string='Billing Person')

    @api.model
    def _partner_type_selection(self):
        return self.env['res.partner']._fields['mobile_customer_type'] \
            ._description_selection(self.env)

    @api.depends('year', 'month_from', 'month_to')
    def _compute_dates(self):
        for rec in self:
            rec.date_from = False
            rec.date_to = False
            rec.month_count = 0
            if not (rec.year and rec.month_from and rec.month_to):
                continue
            month_from = int(rec.month_from)
            month_to = int(rec.month_to)
            if month_to < month_from:
                continue
            rec.date_from = date(rec.year, month_from, 1)
            rec.date_to = date(
                rec.year, month_to, calendar.monthrange(rec.year, month_to)[1])
            rec.month_count = month_to - month_from + 1

    @api.constrains('year', 'month_from', 'month_to')
    def _check_dates(self):
        for rec in self:
            if rec.year and not (1900 <= rec.year <= 2999):
                raise ValidationError(_('Please enter a valid four digit Year.'))
            if rec.month_from and rec.month_to and int(rec.month_to) < int(rec.month_from):
                raise ValidationError(_('Month From cannot be greater than Month To.'))

    @api.onchange('partner_type')
    def _onchange_partner_type(self):
        domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
        if self.partner_type:
            domain += [('mobile_customer_type', '=', self.partner_type)]
        return {'domain': {'partner_id': domain}}

    @api.onchange('zone_level')
    def _onchange_zone_level(self):
        self.country_ids = False
        self.cluster_ids = False
        self.division_ids = False
        self.region_ids = False
        self.area_ids = False
        self.territory_ids = False
        self.thana_ids = False
        self.market_ids = False

    def _get_selected_zone_records(self):
        self.ensure_one()
        return {
            'country': self.country_ids,
            'cluster': self.cluster_ids,
            'division': self.division_ids,
            'region': self.region_ids,
            'area': self.area_ids,
            'territory': self.territory_ids,
            'thana': self.thana_ids,
            'market': self.market_ids,
        }[self.zone_level]

    def _compute_sales_rows(self):
        self.ensure_one()
        params = {
            'start_date': self.date_from,
            'end_date': self.date_to,
        }

        partner_filter = ''
        if self.partner_id:
            partner_filter = 'AND rp.id = %(partner_id)s'
            params['partner_id'] = self.partner_id.id

        partner_type_filter = ''
        if self.partner_type:
            partner_type_filter = 'AND rp.mobile_customer_type = %(partner_type)s'
            params['partner_type'] = self.partner_type

        crm_team_filter_amv = ''
        if self.crm_team_id:
            crm_team_filter_amv = 'AND amv.team_id = %(crm_team_id)s'
            params['crm_team_id'] = self.crm_team_id.id

        salesperson_filter_amv = ''
        if self.salesperson_id:
            salesperson_filter_amv = 'AND amv.invoice_user_id = %(salesperson_id)s'
            params['salesperson_id'] = self.salesperson_id.id

        zone_filter = ''
        selected_zones = self._get_selected_zone_records()
        if selected_zones:
            zone_filter = 'AND rp.{0} IN %(zone_ids)s'.format(
                ZONE_FIELD_MAP[self.zone_level])
            params['zone_ids'] = tuple(selected_zones.ids)

        self.env.cr.execute(_CREDIT_LIMIT_DUE_SQL.format(
            partner_filter=partner_filter,
            partner_type_filter=partner_type_filter,
            zone_filter=zone_filter,
            crm_team_filter_amv=crm_team_filter_amv,
            salesperson_filter_amv=salesperson_filter_amv,
        ), params)
        return self.env.cr.dictfetchall()

    def _build_report_data(self):
        self.ensure_one()
        sql_rows = self._compute_sales_rows()

        partners = self.env['res.partner'].sudo().browse(
            [row['partner_id'] for row in sql_rows])
        due_by_partner = {partner.id: partner.due_amount for partner in partners}

        month_count = self.month_count or 1

        rows = []
        for sql_row in sql_rows:
            credit_limit = sql_row['credit_limit'] or 0.0
            net_sales = sql_row['net_sales'] or 0.0
            due_amount = due_by_partner.get(sql_row['partner_id'], 0.0) or 0.0
            if not (credit_limit or net_sales or due_amount):
                continue
            rows.append({
                'partner_name': sql_row['partner_name'] or '',
                'credit_limit': credit_limit,
                'net_sales': net_sales,
                'monthly_average': net_sales / month_count,
                'due_amount': due_amount,
            })

        total_sales = sum(row['net_sales'] for row in rows)
        return {
            'rows': rows,
            'grand_total': {
                'credit_limit': sum(row['credit_limit'] for row in rows),
                'net_sales': total_sales,
                'monthly_average': total_sales / month_count,
                'due_amount': sum(row['due_amount'] for row in rows),
            },
        }

    def _sales_period_header(self):
        self.ensure_one()
        month_count = self.month_count or 1
        return 'Sales(%d Month%s)' % (month_count, '' if month_count == 1 else '')

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()

        file_name = '%s (%s).xlsx' % (REPORT_FILE_NAME, self.date_to.strftime('%d-%b-%Y'))
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({
            'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        header_name_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        header_name_fmt.set_border()
        header_fmt = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter'})
        header_fmt.set_border()
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        text_fmt.set_border()
        num_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '#,##0.00;(#,##0.00)'})
        num_fmt.set_border()
        total_text_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        total_text_fmt.set_border()
        total_num_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'num_format': '#,##0.00;(#,##0.00)'})
        total_num_fmt.set_border()

        sheet = workbook.add_worksheet('Credit Limit Due Monthly Sales')

        last_col = 4
        sheet.set_column(0, 0, 40)
        sheet.set_column(1, last_col, 18)

        sheet.merge_range(
            0, 0, 0, last_col,
            'GDL %s-%s' % (REPORT_TITLE, self.year), title_fmt)

        headers = [
            ('Customer Name', header_name_fmt),
            ('Credit Limit', header_fmt),
            (self._sales_period_header(), header_fmt),
            ('Monthly Sales', header_fmt),
            ('Due Amount', header_fmt),
        ]
        for col, (header, fmt) in enumerate(headers):
            sheet.write(1, col, header, fmt)

        numeric_keys = ('credit_limit', 'net_sales', 'monthly_average', 'due_amount')

        row = 2
        for entry in data['rows']:
            sheet.write(row, 0, entry['partner_name'], text_fmt)
            for col, key in enumerate(numeric_keys, start=1):
                sheet.write(row, col, round(entry[key], 2), num_fmt)
            row += 1

        sheet.write(row, 0, 'Grand Total', total_text_fmt)
        for col, key in enumerate(numeric_keys, start=1):
            sheet.write(row, col, round(data['grand_total'][key], 2), total_num_fmt)

        sheet.freeze_panes(2, 1)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': REPORT_TITLE,
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=dealer.cust.credit.limit.due.monthly.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
