import base64
from datetime import datetime
from io import BytesIO

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:  # fallback for older Odoo helper packaging
    from odoo.addons.helper import xlsxwriter


# Mirrors sales_zone.wizards.zone_wise_sales_report_wizard.ZONE_LEVELS so the
# wizard offers the same hierarchy. Kept as a local copy to avoid coupling our
# UI strings to refactors of the source module.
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

# zone_level -> res.partner column used to filter the sale order's customer.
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


class DailySalesReportWizard(models.TransientModel):
    _name = "daily.sales.report.wizard"
    _description = "Daily Sales Report"

    # ------------------------------------------------------------------ filters
    start_date = fields.Date(string='Date From', required=True)
    end_date = fields.Date(string='Date To', required=True, default=fields.Date.context_today)

    customer_type_ids = fields.Many2many(
        'daily.sales.customer.type',
        'dsrw_customer_type_rel', 'wizard_id', 'type_id',
        string='Customer Types')
    partner_ids = fields.Many2many(
        'res.partner',
        'dsrw_partner_rel', 'wizard_id', 'partner_id',
        string='Customers',
        domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    shop_ids = fields.Many2many(
        'stock.location',
        'dsrw_shop_rel', 'wizard_id', 'shop_id',
        string='Branch Locations',
        domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")
    state_ids = fields.Many2many(
        'daily.sales.order.state',
        'dsrw_state_rel', 'wizard_id', 'state_id',
        string='Order States')

    # ------------------------------------------------------------- sales zones
    zone_level = fields.Selection(ZONE_LEVELS, string='Zone Level', required=True, default='territory')
    country_ids = fields.Many2many(
        'res.country', 'dsrw_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'dsrw_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'dsrw_division_rel', 'wizard_id', 'division_id', string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'dsrw_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'dsrw_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'dsrw_territory_rel', 'wizard_id', 'territory_id', string='Sales Territories')
    thana_ids = fields.Many2many(
        'district.thana', 'dsrw_thana_rel', 'wizard_id', 'thana_id', string='Thanas/Upazilas')
    market_ids = fields.Many2many(
        'sale.market', 'dsrw_market_rel', 'wizard_id', 'market_id', string='Sales Markets')

    # ----------------------------------------------------------------- output
    line_ids = fields.One2many('daily.sales.report.line', 'wizard_id', string='Report Lines')
    file_data = fields.Binary('Daily Sales Report')

    # ===================================================================== onchange
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_('Date From cannot be greater than Date To.'))

    @api.onchange('customer_type_ids')
    def _onchange_customer_type_ids(self):
        domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
        codes = [t.code for t in self.customer_type_ids if t.code]
        if codes:
            domain += [('mobile_customer_type', 'in', codes)]
        return {'domain': {'partner_ids': domain}}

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

    # =================================================================== helpers
    def _get_zone_field(self):
        return ZONE_FIELD_MAP[self.zone_level][0]

    def _get_selected_zone_records(self):
        """Recordset of zone records selected on the wizard, or empty if none."""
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
        """List of sale.order.state codes to filter on; empty = no state filter."""
        return [s.code for s in self.state_ids if s.code]

    def _get_branch_records(self):
        """Branches to render: the user's selection, or all internal active locations."""
        if self.shop_ids:
            return self.shop_ids.sorted(key=lambda r: (r.complete_name or r.name or '').lower())
        return self.env['stock.location'].search(
            [('usage', '=', 'internal'), ('state', '=', 'done')],
            order='complete_name asc',
        )

    def _get_customer_type_label(self):
        """Comma-separated label of the selected customer types, or 'All'."""
        if self.customer_type_ids:
            return ', '.join(self.customer_type_ids.sorted('sequence').mapped('name'))
        return _('All')

    # ====================================================================== SQL
    def _compute_branch_amounts(self):
        """Return ``{shop_id_or_None: approved_order_amount}`` for matching orders.

        Filters: date range on ``sale_order.date_order``, ``state IN states``,
        optional shop / partner / customer-type / sales-zone restrictions.
        """
        self.ensure_one()
        params = {
            'start_date': fields.Date.to_string(self.start_date),
            'end_date': fields.Date.to_string(self.end_date),
        }

        state_filter = ''
        state_codes = self._get_state_codes()
        if state_codes:
            state_filter = 'AND so.state IN %(states)s'
            params['states'] = tuple(state_codes)

        shop_filter = ''
        if self.shop_ids:
            shop_filter = 'AND so.shop_id IN %(shop_ids)s'
            params['shop_ids'] = tuple(self.shop_ids.ids)

        partner_filter = ''
        if self.partner_ids:
            partner_filter = 'AND so.partner_id IN %(partner_ids)s'
            params['partner_ids'] = tuple(self.partner_ids.ids)

        customer_type_filter = ''
        codes = [t.code for t in self.customer_type_ids if t.code]
        if codes:
            customer_type_filter = 'AND rp.mobile_customer_type IN %(customer_types)s'
            params['customer_types'] = tuple(codes)

        zone_filter = ''
        selected_zones = self._get_selected_zone_records()
        if selected_zones:
            zone_filter = 'AND rp.{0} IN %(zone_ids)s'.format(self._get_zone_field())
            params['zone_ids'] = tuple(selected_zones.ids)

        sql = """
            SELECT so.shop_id AS shop_id,
                   COALESCE(SUM(so.amount_total), 0) AS approved_order_amount
            FROM sale_order so
            JOIN res_partner rp ON rp.id = so.partner_id
            WHERE DATE(so.date_order) BETWEEN %(start_date)s AND %(end_date)s
              {state_filter}
              {shop_filter}
              {partner_filter}
              {customer_type_filter}
              {zone_filter}
            GROUP BY so.shop_id
        """.format(
            state_filter=state_filter,
            shop_filter=shop_filter,
            partner_filter=partner_filter,
            customer_type_filter=customer_type_filter,
            zone_filter=zone_filter,
        )

        self.env.cr.execute(sql, params)
        return {row['shop_id']: float(row['approved_order_amount'] or 0.0)
                for row in self.env.cr.dictfetchall()}

    def _build_report_data(self):
        """Return the dict consumed by Excel + PDF rendering and the View action."""
        self.ensure_one()
        amounts_by_shop = self._compute_branch_amounts()
        branches = self._get_branch_records()
        customer_type_label = self._get_customer_type_label()
        currency = self.env.company.currency_id

        rows = []
        grand_total = 0.0
        for shop in branches:
            amount = amounts_by_shop.pop(shop.id, 0.0)
            rows.append({
                'shop_id': shop.id,
                'shop_name': shop.complete_name or shop.name or '',
                'customer_type_label': customer_type_label,
                'approved_order_amount': amount,
                'currency_id': currency.id,
            })
            grand_total += amount

        # Orders with no shop_id (or for shops that no longer match the
        # internal/done filter) are surfaced as an "Unassigned" row when the
        # user did not explicitly restrict the branch list.
        if not self.shop_ids and amounts_by_shop:
            unassigned_total = sum(amounts_by_shop.values())
            if unassigned_total:
                rows.append({
                    'shop_id': False,
                    'shop_name': _('Unassigned'),
                    'customer_type_label': customer_type_label,
                    'approved_order_amount': unassigned_total,
                    'currency_id': currency.id,
                })
                grand_total += unassigned_total

        applied_filters = []
        if self.partner_ids:
            applied_filters.append((
                _('Customers'),
                ', '.join(self.partner_ids.mapped('display_name')),
            ))
        if self.customer_type_ids:
            applied_filters.append((_('Customer Types'), customer_type_label))
        if self.shop_ids:
            applied_filters.append((
                _('Branch Locations'),
                ', '.join(self.shop_ids.mapped(lambda l: l.complete_name or l.name or '')),
            ))
        if self.state_ids:
            applied_filters.append((
                _('Order States'),
                ', '.join(self.state_ids.sorted('sequence').mapped('name')),
            ))
        zone_label = dict(ZONE_LEVELS)[self.zone_level]
        selected_zones = self._get_selected_zone_records()
        if selected_zones:
            applied_filters.append((zone_label, ', '.join(selected_zones.mapped('display_name'))))

        return {
            'model': self._name,
            'form': self.read()[0],
            'rows': rows,
            'grand_total': grand_total,
            'currency_id': currency.id,
            'currency_symbol': currency.symbol or '',
            'start_date': fields.Date.to_string(self.start_date),
            'end_date': fields.Date.to_string(self.end_date),
            'customer_type_label': customer_type_label,
            'applied_filters': applied_filters,
        }

    # ================================================================ buttons
    def action_view_report(self):
        """Materialise rows as ``daily.sales.report.line`` records and open them."""
        self.ensure_one()
        data = self._build_report_data()

        self.line_ids.unlink()
        Line = self.env['daily.sales.report.line']
        for row in data['rows']:
            Line.create({
                'wizard_id': self.id,
                'shop_id': row['shop_id'] or False,
                'shop_name': row['shop_name'],
                'customer_type_label': row['customer_type_label'],
                'approved_order_amount': row['approved_order_amount'],
                'currency_id': row['currency_id'],
            })

        action = self.env.ref('sale_reports.daily_sales_report_line_action').read()[0]
        action['domain'] = [('wizard_id', '=', self.id)]
        action['context'] = {'search_default_wizard_id': self.id}
        return action

    def download_pdf(self):
        self.ensure_one()
        data = self._build_report_data()
        return self.env.ref(
            'sale_reports.report_daily_sales_report'
        ).with_context(landscape=True).report_action(self, data=data)

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()

        start_str = datetime.strptime(data['start_date'], '%Y-%m-%d').strftime('%d-%b-%Y')
        end_str = datetime.strptime(data['end_date'], '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Daily Sales Report (%s - %s).xlsx" % (start_str, end_str)
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        sub_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        sub_fmt.set_border()
        header_fmt = workbook.add_format({'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True,
                                          'bg_color': '#D9E1F2'})
        header_fmt.set_border()
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        text_fmt.set_border()
        num_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'valign': 'vcenter',
                                       'num_format': '#,##0.00'})
        num_fmt.set_border()
        grand_text_fmt = workbook.add_format({'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
                                              'bg_color': '#FFE699'})
        grand_text_fmt.set_border()
        grand_num_fmt = workbook.add_format({'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
                                             'bg_color': '#FFE699', 'num_format': '#,##0.00'})
        grand_num_fmt.set_border()

        sheet = workbook.add_worksheet('Daily Sales Report')

        last_col = 2
        sheet.set_column(0, 0, 36)
        sheet.set_column(1, 1, 28)
        sheet.set_column(2, 2, 22)

        sheet.merge_range(0, 0, 0, last_col,
                          'Daily Sales Report ({0} - {1})'.format(start_str, end_str), title_fmt)

        applied = '   |   '.join('{0}: {1}'.format(label, value)
                                 for label, value in data['applied_filters'] if value)
        sheet.merge_range(1, 0, 1, last_col, applied or ' ', sub_fmt)

        sheet.write(2, 0, 'Branch Location', header_fmt)
        sheet.write(2, 1, 'Customer Type', header_fmt)
        sheet.write(2, 2, 'Approved Order Amount', header_fmt)

        row = 3
        for entry in data['rows']:
            sheet.write(row, 0, entry['shop_name'] or '', text_fmt)
            sheet.write(row, 1, entry['customer_type_label'] or '', text_fmt)
            sheet.write(row, 2, round(entry['approved_order_amount'] or 0.0, 2), num_fmt)
            row += 1

        sheet.merge_range(row, 0, row, 1, 'Grand Total', grand_text_fmt)
        sheet.write(row, 2, round(data['grand_total'] or 0.0, 2), grand_num_fmt)

        workbook.close()
        file_pointer.seek(0)
        encoded = base64.encodestring(file_pointer.read())
        self.write({'file_data': encoded})
        file_pointer.close()

        return {
            'name': 'Daily Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=daily.sales.report.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
