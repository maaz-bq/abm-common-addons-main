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

# zone_level -> (res.partner field, comodel)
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


class ZoneWiseSalesReportWizard(models.TransientModel):
    _name = "zone.wise.sales.report.wizard"
    _description = "Zone Wise Sales Report"

    file_data = fields.Binary('Zone Wise Sales Report')

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True, default=fields.Date.context_today)

    zone_level = fields.Selection(ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'zwsr_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'zwsr_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'zwsr_division_rel', 'wizard_id', 'division_id', string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'zwsr_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'zwsr_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'zwsr_territory_rel', 'wizard_id', 'territory_id', string='Sales Territories')
    thana_ids = fields.Many2many(
        'district.thana', 'zwsr_thana_rel', 'wizard_id', 'thana_id', string='Thanas/Upazilas')
    market_ids = fields.Many2many(
        'sale.market', 'zwsr_market_rel', 'wizard_id', 'market_id', string='Sales Markets')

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

    bad_debt_account_ids = fields.Many2many(
        'account.account', 'zwsr_bad_debt_acc_rel', 'wizard_id', 'account_id',
        string='Bad Debt Accounts')
    sales_discount_account_ids = fields.Many2many(
        'account.account', 'zwsr_sales_disc_acc_rel', 'wizard_id', 'account_id',
        string='Sales Discount Accounts')
    gift_donation_account_ids = fields.Many2many(
        'account.account', 'zwsr_gift_donation_acc_rel', 'wizard_id', 'account_id',
        string='Gift & Donation Accounts')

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

    def _get_zone_field(self):
        return ZONE_FIELD_MAP[self.zone_level][0]

    def _get_zone_model(self):
        return ZONE_FIELD_MAP[self.zone_level][1]

    def _get_selected_zone_records(self):
        """Recordset of selected zone records on the wizard, or empty if none selected."""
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

    def _get_zone_records(self):
        """All zone records to render in the report, ordered by display name.

        If the user selected specific zone records, return only those; otherwise
        return every record of the selected zone model.
        """
        selected = self._get_selected_zone_records()
        if selected:
            return selected.sorted(key=lambda r: (r.display_name or '').lower())
        return self.env[self._get_zone_model()].search([], order='display_name asc')

    def _get_zone_label_prefix(self):
        return dict(ZONE_LEVELS)[self.zone_level]

    # ----- SQL ---------------------------------------------------------------

    def _compute_zone_data(self):
        """Run the report SQL and return (rows_by_zone_id, totals).

        rows_by_zone_id: dict[zone_id_or_None, list[row_dict]]
        totals: aggregate dict for grand total
        """
        self.ensure_one()
        start_date = fields.Date.to_string(self.start_date)
        end_date = fields.Date.to_string(self.end_date)
        zone_field = self._get_zone_field()

        params = {
            'start_date': start_date,
            'end_date': end_date,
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

        # Selected zones: only restrict if user picked specific zones.
        zone_filter = ''
        selected_zones = self._get_selected_zone_records()
        if selected_zones:
            zone_filter = 'AND rp.{0} IN %(zone_ids)s'.format(zone_field)
            params['zone_ids'] = tuple(selected_zones.ids)

        # account-mapping filters (informational columns only)
        bad_debt_acc_ids = tuple(self.bad_debt_account_ids.ids)
        sales_disc_acc_ids = tuple(self.sales_discount_account_ids.ids)
        gift_donation_acc_ids = tuple(self.gift_donation_account_ids.ids)

        # When the M2m is empty, the sub-select must yield 0 for every partner.
        # Same trick as `provision_filter = "AND (1!=1)"` in sales_collection_report_wizard.
        if bad_debt_acc_ids:
            bad_debt_acc_filter = 'AND amvl.account_id IN %(bad_debt_acc_ids)s'
            params['bad_debt_acc_ids'] = bad_debt_acc_ids
        else:
            bad_debt_acc_filter = 'AND (1!=1)'

        if sales_disc_acc_ids:
            sales_disc_acc_filter = 'AND amvl.account_id IN %(sales_disc_acc_ids)s'
            params['sales_disc_acc_ids'] = sales_disc_acc_ids
        else:
            sales_disc_acc_filter = 'AND (1!=1)'

        if gift_donation_acc_ids:
            gift_donation_acc_filter = 'AND amvl.account_id IN %(gift_donation_acc_ids)s'
            params['gift_donation_acc_ids'] = gift_donation_acc_ids
        else:
            gift_donation_acc_filter = 'AND (1!=1)'

        # Sub-select fragments. We deliberately do not apply crm_team / salesperson
        # filters to opening-balance and bad-debt/discount/gift sub-selects because
        # those join entries (e.g. payments, expense JEs) often have no team /
        # salesperson - they belong to an invoice that DID match. Sales / Sales
        # Return / Invoice Discount, on the other hand, are invoice-driven so the
        # team / salesperson filters apply naturally there.
        sql = """
            SELECT rp.id AS partner_id,
                   rp.name AS partner_name,
                   rp.{zone_field} AS zone_id,
                   COALESCE(op_tbl.op_bl, 0)             AS op_bl,
                   COALESCE(sales_tbl.sales_debit, 0)    AS sales_debit,
                   COALESCE(coll_tbl.coll_credit, 0)     AS coll_credit,
                   COALESCE(ret_tbl.sales_return, 0)     AS sales_return,
                   COALESCE(bd_tbl.bad_debt_amt, 0)      AS bad_debt_amt,
                   COALESCE(sd_tbl.sales_disc_amt, 0)    AS sales_disc_amt,
                   COALESCE(gd_tbl.gift_donation_amt, 0) AS gift_donation_amt,
                   COALESCE(inv_disc_tbl.invoice_discount_amt, 0) AS invoice_discount_amt
            FROM res_partner rp
            -- Opening Balance: receivable lines dated before start_date
            LEFT JOIN (
                SELECT amvl.partner_id,
                       COALESCE(SUM(amvl.debit) - SUM(amvl.credit), 0) AS op_bl
                FROM account_move_line amvl
                WHERE amvl.parent_state = 'posted'
                  AND amvl.account_internal_type = 'receivable'
                  AND DATE(amvl.date) < %(start_date)s
                GROUP BY amvl.partner_id
            ) op_tbl ON op_tbl.partner_id = rp.id
            -- Sales: receivable debits via sales journal in [start, end]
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
            -- Collection: gross receivable credits in [start, end]
            LEFT JOIN (
                SELECT amvl.partner_id,
                       COALESCE(SUM(amvl.credit), 0) AS coll_credit
                FROM account_move_line amvl
                WHERE amvl.parent_state = 'posted'
                  AND amvl.account_internal_type = 'receivable'
                  AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
                GROUP BY amvl.partner_id
            ) coll_tbl ON coll_tbl.partner_id = rp.id
            -- Sales Return: out_refund amount_total in [start, end]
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
            -- Bad Debts: debit-credit on selected GLs (informational; 0 when no GL selected)
            LEFT JOIN (
                SELECT amvl.partner_id,
                       COALESCE(SUM(amvl.debit) - SUM(amvl.credit), 0) AS bad_debt_amt
                FROM account_move_line amvl
                WHERE amvl.parent_state = 'posted'
                  AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
                  {bad_debt_acc_filter}
                GROUP BY amvl.partner_id
            ) bd_tbl ON bd_tbl.partner_id = rp.id
            -- Sales Discount: same shape, restricted to sales_discount_account_ids
            LEFT JOIN (
                SELECT amvl.partner_id,
                       COALESCE(SUM(amvl.debit) - SUM(amvl.credit), 0) AS sales_disc_amt
                FROM account_move_line amvl
                WHERE amvl.parent_state = 'posted'
                  AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
                  {sales_disc_acc_filter}
                GROUP BY amvl.partner_id
            ) sd_tbl ON sd_tbl.partner_id = rp.id
            -- Gift & Donation: same shape, restricted to gift_donation_account_ids
            LEFT JOIN (
                SELECT amvl.partner_id,
                       COALESCE(SUM(amvl.debit) - SUM(amvl.credit), 0) AS gift_donation_amt
                FROM account_move_line amvl
                WHERE amvl.parent_state = 'posted'
                  AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
                  {gift_donation_acc_filter}
                GROUP BY amvl.partner_id
            ) gd_tbl ON gd_tbl.partner_id = rp.id
            -- Invoice Discount: SUM of account_move_line.discount_amount on out_invoice
            -- product lines (mirrors account.move.total_discount_amount which is a
            -- non-stored compute that we cannot read in SQL).
            LEFT JOIN (
                SELECT amv.partner_id,
                       COALESCE(SUM(amvl.discount_amount), 0) AS invoice_discount_amt
                FROM account_move_line amvl
                JOIN account_move amv ON amv.id = amvl.move_id
                WHERE amv.state = 'posted'
                  AND amv.type = 'out_invoice'
                  AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                  AND DATE(amv.invoice_date) BETWEEN %(start_date)s AND %(end_date)s
                  {salesperson_filter_amv}
                  {crm_team_filter_amv}
                GROUP BY amv.partner_id
            ) inv_disc_tbl ON inv_disc_tbl.partner_id = rp.id
            WHERE rp.customer_rank > 0
              {partner_filter}
              {partner_type_filter}
              {zone_filter}
            ORDER BY rp.name
        """.format(
            zone_field=zone_field,
            partner_filter=partner_filter,
            partner_type_filter=partner_type_filter,
            zone_filter=zone_filter,
            salesperson_filter_amv=salesperson_filter_amv,
            crm_team_filter_amv=crm_team_filter_amv,
            bad_debt_acc_filter=bad_debt_acc_filter,
            sales_disc_acc_filter=sales_disc_acc_filter,
            gift_donation_acc_filter=gift_donation_acc_filter,
        )

        self.env.cr.execute(sql, params)
        rows = self.env.cr.dictfetchall()

        # Compute Closing in Python: (Op + Sales) - (Coll + Sales Return)
        # Drop rows where every numeric column is zero.
        rows_by_zone = {}
        totals = self._zero_totals()
        for row in rows:
            row['net_sales'] = row['sales_debit'] - row['sales_return']
            row['net_collection'] = (
                row['coll_credit']
                - (row['bad_debt_amt'] + row['sales_disc_amt'] + row['gift_donation_amt'])
            )
            row['closing_bl'] = (
                row['op_bl'] + row['sales_debit']
                - row['coll_credit'] - row['sales_return']
            )
            if not self._row_has_data(row):
                continue
            rows_by_zone.setdefault(row['zone_id'], []).append(row)
            self._add_to_totals(totals, row)

        return rows_by_zone, totals

    @staticmethod
    def _zero_totals():
        return {
            'op_bl': 0.0,
            'sales_debit': 0.0,
            'coll_credit': 0.0,
            'sales_return': 0.0,
            'bad_debt_amt': 0.0,
            'sales_disc_amt': 0.0,
            'gift_donation_amt': 0.0,
            'invoice_discount_amt': 0.0,
            'net_sales': 0.0,
            'net_collection': 0.0,
            'closing_bl': 0.0,
        }

    @staticmethod
    def _add_to_totals(totals, row):
        for key in totals:
            totals[key] += row.get(key, 0.0) or 0.0

    @staticmethod
    def _row_has_data(row):
        return any((row.get(k) or 0.0) for k in (
            'op_bl', 'sales_debit', 'coll_credit', 'sales_return',
            'bad_debt_amt', 'sales_disc_amt', 'gift_donation_amt',
            'invoice_discount_amt', 'net_sales', 'net_collection', 'closing_bl',
        ))

    # ----- data dict shared by Excel + PDF -----------------------------------

    def _build_report_data(self):
        rows_by_zone, totals = self._compute_zone_data()
        zone_records = self._get_zone_records()

        zones = []
        for zone in zone_records:
            zone_rows = rows_by_zone.pop(zone.id, [])
            if not zone_rows:
                continue
            zone_total = self._zero_totals()
            for row in zone_rows:
                self._add_to_totals(zone_total, row)
            zones.append({
                'zone_id': zone.id,
                'zone_label': '{0}: {1}'.format(self._get_zone_label_prefix(), zone.display_name),
                'rows': zone_rows,
                'total': zone_total,
            })

        # Customers attached to a zone the user did not pick (or with no zone)
        unassigned_rows = []
        for remaining_rows in rows_by_zone.values():
            unassigned_rows.extend(remaining_rows)
        if unassigned_rows:
            unassigned_total = self._zero_totals()
            for row in unassigned_rows:
                self._add_to_totals(unassigned_total, row)
            zones.append({
                'zone_id': None,
                'zone_label': '{0}: Unassigned'.format(self._get_zone_label_prefix()),
                'rows': unassigned_rows,
                'total': unassigned_total,
            })

        return {
            'model': self._name,
            'form': self.read()[0],
            'zones': zones,
            'grand_total': totals,
            'start_date': fields.Date.to_string(self.start_date),
            'end_date': fields.Date.to_string(self.end_date),
            'zone_level_label': self._get_zone_label_prefix(),
            'partner_type_label': dict(self._fields['partner_type'].selection).get(self.partner_type) or '',
            'salesperson_name': self.salesperson_id.name or '',
            'crm_team_name': self.crm_team_id.name or '',
        }

    # ----- buttons -----------------------------------------------------------

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()

        start_str = datetime.strptime(data['start_date'], '%Y-%m-%d').strftime('%d-%b-%Y')
        end_str = datetime.strptime(data['end_date'], '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Zone Wise Sales Report (%s).xlsx" % end_str
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        sub_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        sub_fmt.set_border()
        header_fmt = workbook.add_format({'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        header_fmt.set_border()
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        text_fmt.set_border()
        num_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'valign': 'vcenter'})
        num_fmt.set_border()
        zone_fmt = workbook.add_format({'font_size': 11, 'align': 'left', 'valign': 'vcenter', 'bold': True,
                                        'bg_color': '#D9E1F2'})
        zone_fmt.set_border()
        total_text_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'bold': True})
        total_text_fmt.set_border()
        total_num_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'bold': True})
        total_num_fmt.set_border()
        grand_text_fmt = workbook.add_format({'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
                                              'bg_color': '#FFE699'})
        grand_text_fmt.set_border()
        grand_num_fmt = workbook.add_format({'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
                                             'bg_color': '#FFE699'})
        grand_num_fmt.set_border()

        sheet = workbook.add_worksheet('Zone Wise Sales Report')

        last_col = 11  # Party Name + 11 numeric columns -> 12 columns (0..11)
        sheet.set_column(0, 0, 32)
        sheet.set_column(1, last_col, 16)

        sheet.merge_range(0, 0, 0, last_col,
                          'Zone Wise Sales Report ({0} - {1})'.format(start_str, end_str), title_fmt)

        applied = 'Zone Level: {0}'.format(data['zone_level_label'])
        if data['partner_type_label']:
            applied += '   |   Customer Type: {0}'.format(data['partner_type_label'])
        if data['crm_team_name']:
            applied += '   |   Sales Team: {0}'.format(data['crm_team_name'])
        if data['salesperson_name']:
            applied += '   |   Billing Person: {0}'.format(data['salesperson_name'])
        sheet.merge_range(1, 0, 1, last_col, applied, sub_fmt)

        headers = [
            'Party Name', 'Opening Balance', 'Sales', 'Collection',
            'Sales Return', 'Bad Debts', 'Sales Discount', 'Gift & Donation',
            'Invoice Discount', 'Net Sales', 'Net Collection', 'Closing Balance',
        ]
        for col, header in enumerate(headers):
            sheet.write(2, col, header, header_fmt)

        numeric_keys = (
            'op_bl', 'sales_debit', 'coll_credit', 'sales_return',
            'bad_debt_amt', 'sales_disc_amt', 'gift_donation_amt',
            'invoice_discount_amt', 'net_sales', 'net_collection', 'closing_bl',
        )

        row = 3
        for zone in data['zones']:
            sheet.merge_range(row, 0, row, last_col, zone['zone_label'], zone_fmt)
            row += 1
            for entry in zone['rows']:
                sheet.write(row, 0, entry['partner_name'] or '', text_fmt)
                for idx, key in enumerate(numeric_keys, start=1):
                    sheet.write(row, idx, round(entry.get(key, 0.0) or 0.0, 2), num_fmt)
                row += 1
            sheet.write(row, 0, 'Total', total_text_fmt)
            for idx, key in enumerate(numeric_keys, start=1):
                sheet.write(row, idx, round(zone['total'].get(key, 0.0) or 0.0, 2), total_num_fmt)
            row += 1

        sheet.write(row, 0, 'Grand Total', grand_text_fmt)
        for idx, key in enumerate(numeric_keys, start=1):
            sheet.write(row, idx, round(data['grand_total'].get(key, 0.0) or 0.0, 2), grand_num_fmt)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Zone Wise Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=zone.wise.sales.report.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }

    def download_pdf(self):
        self.ensure_one()
        data = self._build_report_data()
        return self.env.ref(
            'sales_zone.report_zone_wise_sales_report'
        ).with_context(landscape=True).report_action(self, data=data)
