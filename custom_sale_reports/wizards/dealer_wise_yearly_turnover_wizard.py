# -*- coding: utf-8 -*-
import base64
from datetime import date
from io import BytesIO

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

REPORT_TITLE = 'Dealer Wise Yearly Tunrover'

MONTH_LABELS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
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

# zone_level -> res.partner field carrying that zone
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

# Both selects below build (partner, year, month, net_sales) rows that the outer
# query sums per year and per month, so each cell is the Net Sales column of the
# Zone Wise Sales Report (sales_zone) restricted to that month: Sales bucketed
# on the journal entry date less Sales Return bucketed on the invoice date. The
# two years are fetched in one pass, restricted to the window they span so the
# date index still applies, then narrowed to the two years themselves - which
# also keeps the figures right when the same year is picked twice.
_YEARLY_NET_SALES_SQL = """
    WITH movements AS (
        SELECT amvl.partner_id,
               EXTRACT(YEAR FROM amvl.date)::int AS year,
               EXTRACT(MONTH FROM amvl.date)::int AS month,
               SUM(amvl.debit) AS net_sales
        FROM account_move_line amvl
        JOIN account_move amv ON amv.id = amvl.move_id
        JOIN account_journal acc_j ON acc_j.id = amvl.journal_id
        WHERE amvl.parent_state = 'posted'
          AND amvl.account_internal_type = 'receivable'
          AND acc_j.type = 'sale'
          AND DATE(amvl.date) BETWEEN %(range_start)s AND %(range_end)s
          AND EXTRACT(YEAR FROM amvl.date)::int IN %(years)s
          {salesperson_filter_amv}
          {crm_team_filter_amv}
        GROUP BY 1, 2, 3
        UNION ALL
        SELECT amv.partner_id,
               EXTRACT(YEAR FROM amv.invoice_date)::int AS year,
               EXTRACT(MONTH FROM amv.invoice_date)::int AS month,
               -SUM(amv.amount_total) AS net_sales
        FROM account_move amv
        WHERE amv.state = 'posted'
          AND amv.type = 'out_refund'
          AND DATE(amv.invoice_date) BETWEEN %(range_start)s AND %(range_end)s
          AND EXTRACT(YEAR FROM amv.invoice_date)::int IN %(years)s
          {salesperson_filter_amv}
          {crm_team_filter_amv}
        GROUP BY 1, 2, 3
    )
    SELECT m.year AS year,
           m.month AS month,
           SUM(m.net_sales)::float8 AS net_sales
    FROM movements m
    JOIN res_partner rp ON rp.id = m.partner_id
    WHERE rp.customer_rank > 0
      {partner_filter}
      {partner_type_filter}
      {zone_filter}
    GROUP BY m.year, m.month
"""


class DealerWiseYearlyTurnoverWizard(models.TransientModel):
    _name = 'dealer.wise.yearly.turnover.wizard'
    _description = REPORT_TITLE

    file_data = fields.Binary(string=REPORT_TITLE)

    first_year = fields.Integer(
        string='First Year', required=True,
        default=lambda self: fields.Date.context_today(self).year - 1)
    second_year = fields.Integer(
        string='Second Year', required=True,
        default=lambda self: fields.Date.context_today(self).year)

    zone_level = fields.Selection(
        ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'dwyt_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'dwyt_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'dwyt_division_rel', 'wizard_id', 'division_id',
        string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'dwyt_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'dwyt_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'dwyt_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Territories')
    thana_ids = fields.Many2many(
        'district.thana', 'dwyt_thana_rel', 'wizard_id', 'thana_id', string='Thanas/Upazilas')
    market_ids = fields.Many2many(
        'sale.market', 'dwyt_market_rel', 'wizard_id', 'market_id', string='Sales Markets')

    partner_type = fields.Selection(
        selection=lambda self: self._partner_type_selection(), string='Customer Type')
    partner_id = fields.Many2one(
        'res.partner', string='Customer',
        domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    crm_team_id = fields.Many2one('crm.team', string='Sales Team')
    salesperson_id = fields.Many2one('res.users', string='Billing Person')

    @api.model
    def _partner_type_selection(self):
        """The Customer Type values of res.partner, so every real value filters."""
        return self.env['res.partner']._fields['mobile_customer_type'] \
            ._description_selection(self.env)

    @api.constrains('first_year', 'second_year')
    def _check_years(self):
        for rec in self:
            for year in (rec.first_year, rec.second_year):
                if year and not (1900 <= year <= 2999):
                    raise ValidationError(_('Please enter a valid four digit Year.'))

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

    # ----- helpers -----------------------------------------------------------

    @staticmethod
    def _year_suffix(year):
        """2023 -> '23', the two digit suffix the client's column headers use."""
        return '%02d' % (year % 100)

    def _get_selected_zone_records(self):
        """Recordset of selected zone records on the wizard, or empty if none selected."""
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

    # ----- SQL ---------------------------------------------------------------

    def _compute_monthly_net_sales(self):
        """Return {year: [12 floats]} for the two selected years."""
        self.ensure_one()
        years = (self.first_year, self.second_year)
        params = {
            'years': tuple(set(years)),
            'range_start': date(min(years), 1, 1),
            'range_end': date(max(years), 12, 31),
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
            zone_filter = 'AND rp.{0} IN %(zone_ids)s'.format(ZONE_FIELD_MAP[self.zone_level])
            params['zone_ids'] = tuple(selected_zones.ids)

        self.env.cr.execute(_YEARLY_NET_SALES_SQL.format(
            partner_filter=partner_filter,
            partner_type_filter=partner_type_filter,
            zone_filter=zone_filter,
            salesperson_filter_amv=salesperson_filter_amv,
            crm_team_filter_amv=crm_team_filter_amv,
        ), params)

        months_by_year = {year: [0.0] * 12 for year in years}
        for sql_row in self.env.cr.dictfetchall():
            months = months_by_year.get(sql_row['year'])
            if months is None:
                continue
            months[sql_row['month'] - 1] += sql_row['net_sales'] or 0.0
        return months_by_year

    # ----- data dict ---------------------------------------------------------

    @staticmethod
    def _growth(first_sales, second_sales):
        """(second / first) - 1, or None when there is nothing to grow from."""
        if not first_sales:
            return None
        return (second_sales / first_sales) - 1

    def _build_report_data(self):
        self.ensure_one()
        months_by_year = self._compute_monthly_net_sales()
        first_months = months_by_year[self.first_year]
        second_months = months_by_year[self.second_year]

        rows = []
        for index, label in enumerate(MONTH_LABELS):
            first_sales = first_months[index]
            second_sales = second_months[index]
            rows.append({
                'month_label': label,
                'first_sales': first_sales,
                'second_sales': second_sales,
                'variance': second_sales - first_sales,
                'growth': self._growth(first_sales, second_sales),
            })

        first_total = sum(first_months)
        second_total = sum(second_months)
        return {
            'rows': rows,
            # % Growth of the footer is recomputed from the two yearly totals
            # rather than averaging the twelve monthly percentages.
            'grand_total': {
                'month_label': 'Grand Total',
                'first_sales': first_total,
                'second_sales': second_total,
                'variance': second_total - first_total,
                'growth': self._growth(first_total, second_total),
            },
            'headers': [
                'Month',
                'Sales-{0}'.format(self._year_suffix(self.first_year)),
                'Sales-{0}'.format(self._year_suffix(self.second_year)),
                'Variance-{0} to {1}'.format(
                    self._year_suffix(self.first_year),
                    self._year_suffix(self.second_year)),
                '% Growth',
            ],
            'applied_filters': self._applied_filters_labels(),
            'downloaded_on': fields.Datetime.context_timestamp(
                self, fields.Datetime.now()).strftime('%d-%b-%Y %I:%M:%S %p'),
        }

    def _applied_filters_labels(self):
        self.ensure_one()
        out = [
            ('First Year', '{0} (01-Jan-{0} - 31-Dec-{0})'.format(self.first_year)),
            ('Second Year', '{0} (01-Jan-{0} - 31-Dec-{0})'.format(self.second_year)),
            ('Zone Level', dict(ZONE_LEVELS)[self.zone_level]),
        ]
        selected_zones = self._get_selected_zone_records()
        if selected_zones:
            out.append((dict(ZONE_LEVELS)[self.zone_level],
                        ', '.join(selected_zones.mapped('display_name'))))
        if self.partner_type:
            out.append(('Customer Type',
                        dict(self._partner_type_selection())[self.partner_type]))
        if self.partner_id:
            out.append(('Customer', self.partner_id.display_name))
        if self.crm_team_id:
            out.append(('Sales Team', self.crm_team_id.name))
        if self.salesperson_id:
            out.append(('Billing Person', self.salesperson_id.name))
        return out

    # ----- buttons -----------------------------------------------------------

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()

        file_name = '%s (%s to %s).xlsx' % (
            REPORT_TITLE, self.first_year, self.second_year)
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({
            'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        header_fmt = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True,
            'text_wrap': True, 'bg_color': '#D9E1F2'})
        header_fmt.set_border()
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        text_fmt.set_border()
        num_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '#,##0.00;(#,##0.00)'})
        num_fmt.set_border()
        pct_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '0.00%;(0.00%)'})
        pct_fmt.set_border()
        total_text_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699'})
        total_text_fmt.set_border()
        total_num_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '#,##0.00;(#,##0.00)'})
        total_num_fmt.set_border()
        total_pct_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '0.00%;(0.00%)'})
        total_pct_fmt.set_border()
        footer_label_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        footer_value_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'text_wrap': True})

        sheet = workbook.add_worksheet('Dealer Wise Yearly Tunrover')

        last_col = 4  # Month + the two Sales columns + Variance + % Growth
        sheet.set_column(0, 0, 18)
        sheet.set_column(1, 3, 20)
        sheet.set_column(4, 4, 14)

        sheet.merge_range(0, 0, 0, last_col, '{0}-{1} to {2}'.format(
            REPORT_TITLE,
            self._year_suffix(self.first_year),
            self._year_suffix(self.second_year)), title_fmt)

        for col, header in enumerate(data['headers']):
            sheet.write(1, col, header, header_fmt)

        row = 2
        for entry in data['rows']:
            self._write_figures(sheet, row, entry, text_fmt, num_fmt, pct_fmt)
            row += 1

        self._write_figures(sheet, row, data['grand_total'],
                            total_text_fmt, total_num_fmt, total_pct_fmt)

        # The filters behind the figures and the moment the sheet was taken go
        # below the table, as the client asked.
        row += 2
        sheet.write(row, 0, 'Filters', footer_label_fmt)
        row += 1
        for label, value in data['applied_filters']:
            sheet.write(row, 0, label, footer_label_fmt)
            sheet.merge_range(row, 1, row, last_col, value, footer_value_fmt)
            row += 1
        row += 1
        sheet.write(row, 0, 'Downloaded On', footer_label_fmt)
        sheet.merge_range(row, 1, row, last_col, data['downloaded_on'], footer_value_fmt)

        sheet.freeze_panes(2, 1)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': REPORT_TITLE,
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=dealer.wise.yearly.turnover.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }

    @staticmethod
    def _write_figures(sheet, row, entry, label_fmt, num_fmt, pct_fmt):
        """Write one Month / Sales / Sales / Variance / % Growth line."""
        sheet.write(row, 0, entry['month_label'], label_fmt)
        sheet.write(row, 1, round(entry['first_sales'], 2), num_fmt)
        sheet.write(row, 2, round(entry['second_sales'], 2), num_fmt)
        sheet.write(row, 3, round(entry['variance'], 2), num_fmt)
        if entry['growth'] is None:
            sheet.write(row, 4, '', pct_fmt)
        else:
            sheet.write(row, 4, entry['growth'], pct_fmt)
