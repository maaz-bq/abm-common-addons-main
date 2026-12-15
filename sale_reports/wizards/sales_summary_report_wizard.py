# -*- coding: utf-8 -*-
import base64
from datetime import datetime
from io import BytesIO

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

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
    'country': ('country_id', 'res.country'),
    'cluster': ('sale_cluster_id', 'sale.cluster'),
    'division': ('sale_division_id', 'sale.division'),
    'region': ('sale_region_id', 'sale.region'),
    'area': ('sale_area_id', 'sale.area'),
    'territory': ('sale_territory_id', 'sale.territory'),
    'thana': ('thana_id', 'district.thana'),
    'market': ('sale_market_id', 'sale.market'),
}


class SalesSummaryReportWizard(models.TransientModel):
    _name = 'sales.summary.report.wizard'
    _description = 'Sales Summary Report (MTD & YTD)'

    file_data = fields.Binary(string='Sales Summary Report')

    start_date = fields.Date(string='Date From', required=True)
    end_date = fields.Date(
        string='Date To', required=True, default=fields.Date.context_today,
        help='Used for order create-date filters, GL period, order date for undelivered, '
             'and as the “To” date for MTD/YTD collection.')

    zone_level = fields.Selection(
        ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'ssrw_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'ssrw_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'ssrw_division_rel', 'wizard_id', 'division_id',
        string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'ssrw_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'ssrw_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'ssrw_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Territories')
    thana_ids = fields.Many2many(
        'district.thana', 'ssrw_thana_rel', 'wizard_id', 'thana_id',
        string='Thanas/Upazilas')
    market_ids = fields.Many2many(
        'sale.market', 'ssrw_market_rel', 'wizard_id', 'market_id', string='Sales Markets')

    partner_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('special', 'Special Discount'),
    ], string='Customer Type')
    partner_id = fields.Many2one(
        'res.partner', string='Customer',
        domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    crm_team_id = fields.Many2one('crm.team', string='Sales Team')
    salesperson_id = fields.Many2one('res.users', string='Billing Person')

    state_ids = fields.Many2many(
        'daily.sales.order.state',
        'ssrw_state_rel', 'wizard_id', 'state_id',
        string='Order States',
        help='Restricts undelivered amount only. Submission and approved columns ignore this.')

    bad_debt_account_ids = fields.Many2many(
        'account.account', 'ssrw_bad_debt_acc_rel', 'wizard_id', 'account_id',
        string='Bad Debt Accounts')
    sales_discount_account_ids = fields.Many2many(
        'account.account', 'ssrw_sales_disc_acc_rel', 'wizard_id', 'account_id',
        string='Sales Discount Accounts')
    gift_donation_account_ids = fields.Many2many(
        'account.account', 'ssrw_gift_donation_acc_rel', 'wizard_id', 'account_id',
        string='Gift & Donation Accounts')

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_('Date From cannot be greater than Date To.'))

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

    def _get_zone_field(self):
        return ZONE_FIELD_MAP[self.zone_level][0]

    def _get_selected_zone_records(self):
        zone_field_to_m2m = {
            'country': self.country_ids,
            'cluster': self.cluster_ids,
            'division': self.division_ids,
            'region': self.region_ids,
            'area': self.area_ids,
            'territory': self.territory_ids,
            'thana': self.thana_ids,
            'market': self.market_ids,
        }
        return zone_field_to_m2m[self.zone_level]

    def _get_state_codes(self):
        return [s.code for s in self.state_ids if s.code]

    def _zone_bridge_vals(self, start_date, end_date):
        self.ensure_one()
        return {
            'start_date': start_date,
            'end_date': end_date,
            'zone_level': self.zone_level,
            'country_ids': [(6, 0, self.country_ids.ids)],
            'cluster_ids': [(6, 0, self.cluster_ids.ids)],
            'division_ids': [(6, 0, self.division_ids.ids)],
            'region_ids': [(6, 0, self.region_ids.ids)],
            'area_ids': [(6, 0, self.area_ids.ids)],
            'territory_ids': [(6, 0, self.territory_ids.ids)],
            'thana_ids': [(6, 0, self.thana_ids.ids)],
            'market_ids': [(6, 0, self.market_ids.ids)],
            'partner_type': self.partner_type,
            'partner_id': self.partner_id.id,
            'crm_team_id': self.crm_team_id.id,
            'salesperson_id': self.salesperson_id.id,
            'bad_debt_account_ids': [(6, 0, self.bad_debt_account_ids.ids)],
            'sales_discount_account_ids': [(6, 0, self.sales_discount_account_ids.ids)],
            'gift_donation_account_ids': [(6, 0, self.gift_donation_account_ids.ids)],
        }

    def _zone_totals_for_period(self, start_date, end_date):
        """Return grand totals dict from zone wise SQL for the given GL period."""
        self.ensure_one()
        ZW = self.env['zone.wise.sales.report.wizard']
        bridge = ZW.create(self._zone_bridge_vals(start_date, end_date))
        try:
            _rows_by_zone, totals = bridge._compute_zone_data()
        finally:
            bridge.unlink()
        return totals

    def _sale_order_sql_filters(self):
        """Shared fragments for sale.order SQL (partner/zone/team/salesperson)."""
        self.ensure_one()
        params = {}
        partner_filter = ''
        if self.partner_id:
            partner_filter = 'AND so.partner_id = %(partner_id)s'
            params['partner_id'] = self.partner_id.id

        partner_type_filter = ''
        if self.partner_type:
            partner_type_filter = 'AND rp.mobile_customer_type = %(partner_type)s'
            params['partner_type'] = self.partner_type

        crm_team_filter = ''
        if self.crm_team_id:
            crm_team_filter = 'AND so.team_id = %(crm_team_id)s'
            params['crm_team_id'] = self.crm_team_id.id

        salesperson_filter = ''
        if self.salesperson_id:
            salesperson_filter = 'AND so.user_id = %(salesperson_id)s'
            params['salesperson_id'] = self.salesperson_id.id

        zone_filter = ''
        selected = self._get_selected_zone_records()
        if selected:
            zone_field = self._get_zone_field()
            zone_filter = 'AND so.{0} IN %(zone_ids)s'.format(zone_field)
            params['zone_ids'] = tuple(selected.ids)

        return partner_filter, partner_type_filter, crm_team_filter, salesperson_filter, zone_filter, params

    def _compute_submission_total(self):
        """Sum amount_total: non-cancel, date_order in range; wizard state_ids ignored."""
        self.ensure_one()
        d0 = fields.Date.to_string(self.start_date)
        d1 = fields.Date.to_string(self.end_date)
        pf, ptf, ctf, spf, zf, params = self._sale_order_sql_filters()
        params['start_date'] = d0
        params['end_date'] = d1
        sql = """
            SELECT COALESCE(SUM(so.amount_total), 0) AS amt
            FROM sale_order so
            JOIN res_partner rp ON rp.id = so.partner_id
            WHERE so.state != 'cancel'
              AND DATE(so.date_order) BETWEEN %(start_date)s AND %(end_date)s
              {pf}
              {ptf}
              {ctf}
              {spf}
              {zf}
        """.format(pf=pf, ptf=ptf, ctf=ctf, spf=spf, zf=zf)
        self.env.cr.execute(sql, params)
        row = self.env.cr.dictfetchone()
        return float(row['amt'] or 0.0)

    def _compute_approved_total(self):
        """Sum amount_total: approve1 or done, date_order in range; state_ids ignored."""
        self.ensure_one()
        d0 = fields.Date.to_string(self.start_date)
        d1 = fields.Date.to_string(self.end_date)
        pf, ptf, ctf, spf, zf, params = self._sale_order_sql_filters()
        params['start_date'] = d0
        params['end_date'] = d1
        sql = """
            SELECT COALESCE(SUM(so.amount_total), 0) AS amt
            FROM sale_order so
            JOIN res_partner rp ON rp.id = so.partner_id
            WHERE so.state IN ('approve1', 'done')
              AND DATE(so.date_order) BETWEEN %(start_date)s AND %(end_date)s
              {pf}
              {ptf}
              {ctf}
              {spf}
              {zf}
        """.format(pf=pf, ptf=ptf, ctf=ctf, spf=spf, zf=zf)
        self.env.cr.execute(sql, params)
        row = self.env.cr.dictfetchone()
        return float(row['amt'] or 0.0)

    def _compute_undelivered_amount_total(self):
        """Same undelivered amount as Job Order Production Qty (qty * price_unit); date_order range."""
        self.ensure_one()
        domain = [
            ('order_id.state', '!=', 'cancel'),
            ('order_id.date_order', '>=', self.start_date),
            ('order_id.date_order', '<=', self.end_date),
        ]
        codes = self._get_state_codes()
        if codes:
            domain.append(('order_id.state', 'in', codes))
        if self.partner_id:
            domain.append(('order_id.partner_id', '=', self.partner_id.id))
        if self.partner_type:
            domain.append(
                ('order_id.partner_id.mobile_customer_type', '=', self.partner_type))
        selected = self._get_selected_zone_records()
        if selected:
            zf = 'order_id.%s' % self._get_zone_field()
            domain.append((zf, 'in', selected.ids))
        if self.crm_team_id:
            domain.append(('order_id.team_id', '=', self.crm_team_id.id))
        if self.salesperson_id:
            domain.append(('order_id.user_id', '=', self.salesperson_id.id))

        total = 0.0
        for line in self.env['sale.order.line'].search(domain, order='order_id desc, id desc'):
            ud = (line.product_uom_qty or 0.0) - (line.qty_delivered or 0.0)
            total += ud * (line.price_unit or 0.0)
        return total

    @staticmethod
    def _first_day_of_month(d):
        return d.replace(day=1)

    @staticmethod
    def _first_day_of_year(d):
        return d.replace(month=1, day=1)

    def _build_report_data(self):
        self.ensure_one()
        totals_main = self._zone_totals_for_period(self.start_date, self.end_date)
        end_d = self.end_date
        mtd_start = self._first_day_of_month(end_d)
        ytd_start = self._first_day_of_year(end_d)
        totals_mtd = self._zone_totals_for_period(mtd_start, end_d)
        totals_ytd = self._zone_totals_for_period(ytd_start, end_d)

        submission = self._compute_submission_total()
        approved = self._compute_approved_total()
        undelivered = self._compute_undelivered_amount_total()

        rows = [
            {
                'label': 'Total Sales Order/Quotation Submission Value',
                'amount': submission,
            },
            {
                'label': 'Approved Order Amount /Accounts Approval',
                'amount': approved,
            },
            {
                'label': 'Total Invoice Amount/Delivery amount',
                'amount': totals_main.get('net_sales') or 0.0,
            },
            {
                'label': 'Total Collection',
                'amount': totals_main.get('net_collection') or 0.0,
            },
            {
                'label': 'Total Undelivered Amount',
                'amount': undelivered,
            },
            {
                'label': 'MTD Collection',
                'amount': totals_mtd.get('net_collection') or 0.0,
            },
            {
                'label': 'YTD Collection',
                'amount': totals_ytd.get('net_collection') or 0.0,
            },
            {
                'label': 'Discount',
                'amount': totals_main.get('sales_disc_amt') or 0.0,
            },
            {
                'label': 'Gift & Donation',
                'amount': totals_main.get('gift_donation_amt') or 0.0,
            },
            {
                'label': 'Bad Debt',
                'amount': totals_main.get('bad_debt_amt') or 0.0,
            },
        ]

        return {
            'model': self._name,
            'form': self.read()[0],
            'rows': rows,
            'start_date': fields.Date.to_string(self.start_date),
            'end_date': fields.Date.to_string(self.end_date),
            'mtd_start': fields.Date.to_string(mtd_start),
            'ytd_start': fields.Date.to_string(ytd_start),
            'applied_filters': self._applied_filters_labels(),
        }

    def _applied_filters_labels(self):
        self.ensure_one()
        out = []
        zone_label = dict(ZONE_LEVELS)[self.zone_level]
        sel = self._get_selected_zone_records()
        if sel:
            out.append((zone_label, ', '.join(sel.mapped('display_name'))))
        if self.partner_type:
            out.append((_('Customer Type'), dict(self._fields['partner_type'].selection).get(
                self.partner_type) or ''))
        if self.partner_id:
            out.append((_('Customer'), self.partner_id.display_name))
        if self.crm_team_id:
            out.append((_('Sales Team'), self.crm_team_id.display_name))
        if self.salesperson_id:
            out.append((_('Billing Person'), self.salesperson_id.display_name))
        if self.state_ids:
            out.append((_('Order States (undelivered only)'),
                        ', '.join(self.state_ids.sorted('sequence').mapped('name'))))
        return out

    def download_pdf(self):
        self.ensure_one()
        data = self._build_report_data()
        return self.env.ref(
            'sale_reports.report_sales_summary_report'
        ).with_context(landscape=False).report_action(self, data=data)

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()

        start_str = datetime.strptime(data['start_date'], '%Y-%m-%d').strftime('%d-%b-%Y')
        end_str = datetime.strptime(data['end_date'], '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = 'Sales Summary Report MTD YTD (%s - %s).xlsx' % (start_str, end_str)
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({
            'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        sub_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        sub_fmt.set_border()
        hdr_fmt = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#D9E1F2'})
        hdr_fmt.set_border()
        name_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        name_fmt.set_border()
        num_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '#,##0.00'})
        num_fmt.set_border()
        note_fmt = workbook.add_format({'font_size': 9, 'align': 'left', 'valign': 'vcenter'})
        note_fmt.set_border()

        sheet = workbook.add_worksheet('Sales Summary')
        sheet.set_column(0, 0, 52)
        sheet.set_column(1, 1, 22)

        sheet.merge_range(0, 0, 0, 1, 'Sales Sumarry Report ( MTD & YTD)', title_fmt)

        applied = '   |   '.join(
            '{0}: {1}'.format(lbl, val) for lbl, val in data['applied_filters'] if val)
        sheet.merge_range(1, 0, 1, 1,
                          'Period: {0} - {1}{2}'.format(
                              start_str, end_str,
                              ('  |  ' + applied) if applied else ''),
                          sub_fmt)

        sheet.write(2, 0, 'Name', hdr_fmt)
        sheet.write(2, 1, 'Amount', hdr_fmt)

        row = 3
        for entry in data['rows']:
            sheet.write(row, 0, entry['label'], name_fmt)
            sheet.write(row, 1, round(entry['amount'] or 0.0, 2), num_fmt)
            row += 1

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': 'Sales Summary Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=sales.summary.report.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
