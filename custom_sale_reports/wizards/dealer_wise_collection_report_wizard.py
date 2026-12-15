# -*- coding: utf-8 -*-
import base64
from io import BytesIO

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

REPORT_TITLE = 'Dealer wise total collection report against the sales in each period(month)'
REPORT_FILE_NAME = 'Dealer Wise Total Collection Report'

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

# Every movement block below contributes (partner, month, sales, collection)
# rows that the outer query sums per customer and per month. Total Sales is the
# Net Sales column of the Zone Wise Sales Report (Sales - Sales Return) and
# Total Collection is its Net Collection column (gross receivable credits less
# the bad debt, sales discount and gift & donation account mappings), so this
# report reconciles with that one run over the same range and filters.

# Sales: receivable debits booked through a sales journal, on the entry date.
_SALES_SELECT = """
        SELECT amvl.partner_id,
               DATE_TRUNC('month', amvl.date)::date AS period,
               SUM(amvl.debit) AS net_sales,
               0 AS net_collection
        FROM account_move_line amvl
        JOIN account_move amv ON amv.id = amvl.move_id
        JOIN account_journal acc_j ON acc_j.id = amvl.journal_id
        WHERE amvl.parent_state = 'posted'
          AND amvl.account_internal_type = 'receivable'
          AND acc_j.type = 'sale'
          AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
          {salesperson_filter_amv}
          {crm_team_filter_amv}
        GROUP BY 1, 2
"""

# Sales Return: posted credit notes on the invoice date, reducing Total Sales.
_SALES_RETURN_SELECT = """
        SELECT amv.partner_id,
               DATE_TRUNC('month', amv.invoice_date)::date AS period,
               -SUM(amv.amount_total) AS net_sales,
               0 AS net_collection
        FROM account_move amv
        WHERE amv.state = 'posted'
          AND amv.type = 'out_refund'
          AND DATE(amv.invoice_date) BETWEEN %(start_date)s AND %(end_date)s
          {salesperson_filter_amv}
          {crm_team_filter_amv}
        GROUP BY 1, 2
"""

# Collection: gross receivable credits, whatever journal they come from. The
# Sales Team / Billing Person filters are deliberately not applied here nor to
# the account mappings below: those entries (payments, expense JEs) usually
# carry no team or salesperson although they settle an invoice that did match,
# which is how the Zone Wise Sales Report treats them too.
_COLLECTION_SELECT = """
        SELECT amvl.partner_id,
               DATE_TRUNC('month', amvl.date)::date AS period,
               0 AS net_sales,
               SUM(amvl.credit) AS net_collection
        FROM account_move_line amvl
        WHERE amvl.parent_state = 'posted'
          AND amvl.account_internal_type = 'receivable'
          AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
        GROUP BY 1, 2
"""

# Account mapping: debit - credit on the selected GLs, reducing Total
# Collection. Rendered once per mapping field, and left out entirely when that
# field is empty so it contributes nothing.
_ACCOUNT_MAPPING_SELECT = """
        SELECT amvl.partner_id,
               DATE_TRUNC('month', amvl.date)::date AS period,
               0 AS net_sales,
               -(SUM(amvl.debit) - SUM(amvl.credit)) AS net_collection
        FROM account_move_line amvl
        WHERE amvl.parent_state = 'posted'
          AND amvl.account_id IN %({param})s
          AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
        GROUP BY 1, 2
"""

_DEALER_COLLECTION_SQL = """
    WITH movements AS (
        {movement_selects}
    )
    SELECT rp.id AS partner_id,
           rp.name AS partner_name,
           rp.sale_cluster_id AS cluster_id,
           m.period AS period,
           SUM(m.net_sales)::float8 AS net_sales,
           SUM(m.net_collection)::float8 AS net_collection
    FROM movements m
    JOIN res_partner rp ON rp.id = m.partner_id
    WHERE rp.customer_rank > 0
      {partner_filter}
      {partner_type_filter}
      {zone_filter}
    GROUP BY rp.id, rp.name, rp.sale_cluster_id, m.period
    ORDER BY rp.name
"""


class DealerWiseCollectionReportWizard(models.TransientModel):
    _name = 'dealer.wise.collection.report.wizard'
    _description = REPORT_TITLE

    file_data = fields.Binary(string='Dealer Wise Total Collection Report')

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(
        string='End Date', required=True, default=fields.Date.context_today)

    zone_level = fields.Selection(
        ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'dwcr_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'dwcr_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'dwcr_division_rel', 'wizard_id', 'division_id',
        string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'dwcr_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'dwcr_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'dwcr_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Territories')
    thana_ids = fields.Many2many(
        'district.thana', 'dwcr_thana_rel', 'wizard_id', 'thana_id', string='Thanas/Upazilas')
    market_ids = fields.Many2many(
        'sale.market', 'dwcr_market_rel', 'wizard_id', 'market_id', string='Sales Markets')

    partner_type = fields.Selection(
        selection=lambda self: self._partner_type_selection(), string='Customer Type')
    partner_id = fields.Many2one(
        'res.partner', string='Customer',
        domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    crm_team_id = fields.Many2one('crm.team', string='Sales Team')
    salesperson_id = fields.Many2one('res.users', string='Billing Person')

    bad_debt_account_ids = fields.Many2many(
        'account.account', 'dwcr_bad_debt_acc_rel', 'wizard_id', 'account_id',
        string='Bad Debt Accounts')
    sales_discount_account_ids = fields.Many2many(
        'account.account', 'dwcr_sales_disc_acc_rel', 'wizard_id', 'account_id',
        string='Sales Discount Accounts')
    gift_donation_account_ids = fields.Many2many(
        'account.account', 'dwcr_gift_donation_acc_rel', 'wizard_id', 'account_id',
        string='Gift & Donation Accounts')

    @api.model
    def _partner_type_selection(self):
        """The Customer Type values of res.partner, so every real value filters."""
        return self.env['res.partner']._fields['mobile_customer_type'] \
            ._description_selection(self.env)

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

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

    def _get_periods(self):
        """First day of every calendar month the selected range touches.

        The first and last months are only reported for the part of them that
        falls inside Start Date / End Date.
        """
        self.ensure_one()
        periods = []
        period = self.start_date.replace(day=1)
        last_period = self.end_date.replace(day=1)
        while period <= last_period:
            periods.append(period)
            period += relativedelta(months=1)
        return periods

    # ----- SQL ---------------------------------------------------------------

    def _compute_monthly_rows(self):
        """One row per customer and month with its Total Sales / Total Collection."""
        self.ensure_one()
        params = {
            'start_date': self.start_date,
            'end_date': self.end_date,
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

        invoice_filters = {
            'salesperson_filter_amv': salesperson_filter_amv,
            'crm_team_filter_amv': crm_team_filter_amv,
        }
        movement_selects = [
            _SALES_SELECT.format(**invoice_filters),
            _SALES_RETURN_SELECT.format(**invoice_filters),
            _COLLECTION_SELECT,
        ]
        account_mappings = [
            ('bad_debt_acc_ids', self.bad_debt_account_ids),
            ('sales_disc_acc_ids', self.sales_discount_account_ids),
            ('gift_donation_acc_ids', self.gift_donation_account_ids),
        ]
        for param, accounts in account_mappings:
            if not accounts:
                continue
            movement_selects.append(_ACCOUNT_MAPPING_SELECT.format(param=param))
            params[param] = tuple(accounts.ids)

        self.env.cr.execute(_DEALER_COLLECTION_SQL.format(
            movement_selects='        UNION ALL\n'.join(movement_selects),
            partner_filter=partner_filter,
            partner_type_filter=partner_type_filter,
            zone_filter=zone_filter,
        ), params)
        return self.env.cr.dictfetchall()

    # ----- data dict ---------------------------------------------------------

    def _build_report_data(self):
        self.ensure_one()
        periods = self._get_periods()
        period_index = {period: index for index, period in enumerate(periods)}

        by_partner = {}
        for sql_row in self._compute_monthly_rows():
            index = period_index.get(sql_row['period'])
            if index is None:
                continue
            row = by_partner.setdefault(sql_row['partner_id'], {
                'partner_name': sql_row['partner_name'] or '',
                'cluster_id': sql_row['cluster_id'],
                'sales': [0.0] * len(periods),
                'collections': [0.0] * len(periods),
            })
            row['sales'][index] += sql_row['net_sales'] or 0.0
            row['collections'][index] += sql_row['net_collection'] or 0.0

        # The cluster AGM is reached through the ORM rather than joined in the
        # SQL above so the report stays on the field path the client asked for.
        clusters = self.env['sale.cluster'].sudo().browse(
            {row['cluster_id'] for row in by_partner.values() if row['cluster_id']})
        lead_by_cluster = {
            cluster.id: cluster.agm_employee_id.name or '' for cluster in clusters}

        rows = []
        for row in by_partner.values():
            if not any(row['sales']) and not any(row['collections']):
                continue
            row['team_leader'] = lead_by_cluster.get(row['cluster_id'], '')
            row['total_sales'] = sum(row['sales'])
            row['total_collection'] = sum(row['collections'])
            rows.append(row)

        # Ranked by Total Sales descending, as the format delivered by the
        # client is.
        rows.sort(key=lambda r: (-r['total_sales'], (r['partner_name'] or '').lower()))

        return {
            'periods': periods,
            'rows': rows,
            'period_sales_totals': [
                sum(row['sales'][index] for row in rows) for index in range(len(periods))],
            'period_collection_totals': [
                sum(row['collections'][index] for row in rows) for index in range(len(periods))],
            'grand_total_sales': sum(row['total_sales'] for row in rows),
            'grand_total_collection': sum(row['total_collection'] for row in rows),
            'applied_filters': self._applied_filters_labels(),
        }

    def _applied_filters_labels(self):
        self.ensure_one()
        month_count = len(self._get_periods())
        out = [
            ('Period', '{0} - {1} ({2} Month{3})'.format(
                self.start_date.strftime('%d-%b-%Y'),
                self.end_date.strftime('%d-%b-%Y'),
                month_count, '' if month_count == 1 else 's')),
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
        # The account mappings change Total Collection, so the sheet says which
        # accounts were behind the figures.
        for label, accounts in (
            ('Bad Debt Accounts', self.bad_debt_account_ids),
            ('Sales Discount Accounts', self.sales_discount_account_ids),
            ('Gift & Donation Accounts', self.gift_donation_account_ids),
        ):
            if accounts:
                out.append((label, ', '.join(accounts.mapped('display_name'))))
        return out

    # ----- buttons -----------------------------------------------------------

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()
        periods = data['periods']

        file_name = '%s (%s).xlsx' % (REPORT_FILE_NAME, self.end_date.strftime('%d-%b-%Y'))
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({
            'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        sub_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True,
            'text_wrap': True})
        sub_fmt.set_border()
        header_fmt = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True,
            'text_wrap': True, 'bg_color': '#D9E1F2'})
        header_fmt.set_border()
        total_header_fmt = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True,
            'text_wrap': True, 'bg_color': '#FFE699'})
        total_header_fmt.set_border()
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        text_fmt.set_border()
        num_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '#,##0.00;(#,##0.00)'})
        num_fmt.set_border()
        total_text_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699'})
        total_text_fmt.set_border()
        total_num_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '#,##0.00;(#,##0.00)'})
        total_num_fmt.set_border()

        sheet = workbook.add_worksheet('Dealer Wise Collection')

        # Customer Wise Sales, Team Leader, then Total Sales / Total Collection
        # per month, the same pair for the whole period once the range spans
        # several months, and Remarks.
        show_period_total = len(periods) > 1
        group_count = len(periods) + (1 if show_period_total else 0)
        remarks_col = 2 + 2 * group_count
        last_col = remarks_col
        sheet.set_column(0, 0, 40)
        sheet.set_column(1, 1, 26)
        sheet.set_column(2, remarks_col - 1, 18)
        sheet.set_column(remarks_col, remarks_col, 24)

        sheet.merge_range(0, 0, 0, last_col, REPORT_TITLE, title_fmt)

        applied = '   |   '.join(
            '{0}: {1}'.format(label, value) for label, value in data['applied_filters'])
        sheet.merge_range(1, 0, 1, last_col, applied, sub_fmt)

        sheet.merge_range(2, 0, 3, 0, 'Customer Wise Sales', header_fmt)
        sheet.merge_range(2, 1, 3, 1, 'Team Leader', header_fmt)

        group_labels = [period.strftime('%b-%Y') for period in periods]
        if show_period_total:
            group_labels.append('Total-{0} ({1} Months)'.format(
                self.end_date.strftime('%y'), len(periods)))
        for group, label in enumerate(group_labels):
            first_col = 2 + 2 * group
            group_fmt = total_header_fmt if show_period_total and group == len(periods) \
                else header_fmt
            sheet.merge_range(2, first_col, 2, first_col + 1, label, group_fmt)
            sheet.write(3, first_col, 'Total Sales', group_fmt)
            sheet.write(3, first_col + 1, 'Total Collection', group_fmt)
        sheet.merge_range(2, remarks_col, 3, remarks_col, 'Remarks', header_fmt)

        row = 4
        for entry in data['rows']:
            sheet.write(row, 0, entry['partner_name'], text_fmt)
            sheet.write(row, 1, entry['team_leader'], text_fmt)
            for index in range(len(periods)):
                col = 2 + 2 * index
                sheet.write(row, col, round(entry['sales'][index], 2), num_fmt)
                sheet.write(row, col + 1, round(entry['collections'][index], 2), num_fmt)
            if show_period_total:
                col = 2 + 2 * len(periods)
                sheet.write(row, col, round(entry['total_sales'], 2), num_fmt)
                sheet.write(row, col + 1, round(entry['total_collection'], 2), num_fmt)
            sheet.write(row, remarks_col, '', text_fmt)
            row += 1

        sheet.write(row, 0, 'Grand Total', total_text_fmt)
        sheet.write(row, 1, '', total_text_fmt)
        for index in range(len(periods)):
            col = 2 + 2 * index
            sheet.write(row, col, round(data['period_sales_totals'][index], 2), total_num_fmt)
            sheet.write(row, col + 1,
                        round(data['period_collection_totals'][index], 2), total_num_fmt)
        if show_period_total:
            col = 2 + 2 * len(periods)
            sheet.write(row, col, round(data['grand_total_sales'], 2), total_num_fmt)
            sheet.write(row, col + 1, round(data['grand_total_collection'], 2), total_num_fmt)
        sheet.write(row, remarks_col, '', total_text_fmt)

        sheet.freeze_panes(4, 2)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': REPORT_TITLE,
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=dealer.wise.collection.report.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
