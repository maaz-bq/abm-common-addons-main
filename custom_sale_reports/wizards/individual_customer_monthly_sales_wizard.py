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

MONTH_LABELS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]

# Net Sales = Sales - Sales Return, using the same definitions as the Net Sales
# column of the Zone Wise Sales Report (sales_zone). Sales are bucketed on the
# journal entry date, sales returns on the invoice date, exactly as they are
# there, so a full year of this report reconciles with that one.
_MONTHLY_NET_SALES_SQL = """
    WITH sales AS (
        SELECT amvl.partner_id,
               EXTRACT(MONTH FROM amvl.date)::int AS month,
               SUM(amvl.debit) AS amount
        FROM account_move_line amvl
        JOIN account_journal acc_j ON acc_j.id = amvl.journal_id
        WHERE amvl.parent_state = 'posted'
          AND amvl.account_internal_type = 'receivable'
          AND acc_j.type = 'sale'
          AND DATE(amvl.date) BETWEEN %(start_date)s AND %(end_date)s
        GROUP BY 1, 2
    ), returns AS (
        SELECT amv.partner_id,
               EXTRACT(MONTH FROM amv.invoice_date)::int AS month,
               SUM(amv.amount_total) AS amount
        FROM account_move amv
        WHERE amv.state = 'posted'
          AND amv.type = 'out_refund'
          AND DATE(amv.invoice_date) BETWEEN %(start_date)s AND %(end_date)s
        GROUP BY 1, 2
    )
    SELECT rp.id AS partner_id,
           rp.name AS partner_name,
           COALESCE(s.month, r.month) AS month,
           COALESCE(s.amount, 0) - COALESCE(r.amount, 0) AS net_sales
    FROM sales s
    FULL OUTER JOIN returns r
        ON r.partner_id = s.partner_id AND r.month = s.month
    JOIN res_partner rp ON rp.id = COALESCE(s.partner_id, r.partner_id)
    WHERE rp.customer_rank > 0
      {partner_filter}
      {partner_type_filter}
    ORDER BY rp.name
"""


class IndividualCustomerMonthlySalesWizard(models.TransientModel):
    _name = 'individual.customer.monthly.sales.wizard'
    _description = 'Individual Customer Sales for Each Month'

    file_data = fields.Binary(string='Individual Customer Sales for Each Month')

    year = fields.Integer(
        string='Year', required=True,
        default=lambda self: fields.Date.context_today(self).year)

    partner_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('special', 'Special Discount'),
    ], string='Customer Type')
    partner_id = fields.Many2one(
        'res.partner', string='Customer',
        domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")

    @api.constrains('year')
    def _check_year(self):
        for rec in self:
            if rec.year and not (1900 <= rec.year <= 2999):
                raise ValidationError(_('Please enter a valid four digit Year.'))

    @api.onchange('partner_type')
    def _onchange_partner_type(self):
        domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
        if self.partner_type:
            domain += [('mobile_customer_type', '=', self.partner_type)]
        return {'domain': {'partner_id': domain}}

    # ----- SQL ---------------------------------------------------------------

    def _compute_monthly_net_sales(self):
        """Return [{'partner_name': str, 'months': [12 floats], 'grand_total': float}].

        Customers whose twelve months are all zero are dropped, mirroring the
        Zone Wise Sales Report which hides rows without any figure.
        """
        self.ensure_one()
        params = {
            'start_date': date(self.year, 1, 1),
            'end_date': date(self.year, 12, 31),
        }

        partner_filter = ''
        if self.partner_id:
            partner_filter = 'AND rp.id = %(partner_id)s'
            params['partner_id'] = self.partner_id.id

        partner_type_filter = ''
        if self.partner_type:
            partner_type_filter = 'AND rp.mobile_customer_type = %(partner_type)s'
            params['partner_type'] = self.partner_type

        self.env.cr.execute(_MONTHLY_NET_SALES_SQL.format(
            partner_filter=partner_filter,
            partner_type_filter=partner_type_filter,
        ), params)

        by_partner = {}
        for entry in self.env.cr.dictfetchall():
            row = by_partner.setdefault(entry['partner_id'], {
                'partner_name': entry['partner_name'] or '',
                'months': [0.0] * 12,
            })
            row['months'][entry['month'] - 1] += entry['net_sales'] or 0.0

        rows = []
        for row in by_partner.values():
            if not any(row['months']):
                continue
            row['grand_total'] = sum(row['months'])
            rows.append(row)

        rows.sort(key=lambda r: (r['partner_name'] or '').lower())
        return rows

    # ----- data dict ---------------------------------------------------------

    def _build_report_data(self):
        self.ensure_one()
        rows = self._compute_monthly_net_sales()
        month_totals = [
            sum(row['months'][index] for row in rows) for index in range(12)
        ]
        return {
            'rows': rows,
            'month_totals': month_totals,
            'grand_total': sum(month_totals),
            'applied_filters': self._applied_filters_labels(),
        }

    def _applied_filters_labels(self):
        self.ensure_one()
        out = [('Year', str(self.year))]
        if self.partner_type:
            out.append(('Customer Type',
                        dict(self._fields['partner_type'].selection)[self.partner_type]))
        if self.partner_id:
            out.append(('Customer', self.partner_id.display_name))
        return out

    # ----- buttons -----------------------------------------------------------

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()

        file_name = 'Individual Customer Sales for Each Month (%s).xlsx' % self.year
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        title_fmt = workbook.add_format({
            'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True})
        title_fmt.set_border()
        sub_fmt = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'bold': True})
        sub_fmt.set_border()
        header_fmt = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True,
            'text_wrap': True, 'bg_color': '#D9E1F2'})
        header_fmt.set_border()
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter'})
        text_fmt.set_border()
        num_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '#,##0.00'})
        num_fmt.set_border()
        total_text_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699'})
        total_text_fmt.set_border()
        total_num_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '#,##0.00'})
        total_num_fmt.set_border()

        sheet = workbook.add_worksheet('Customer Monthly Sales')

        last_col = 13  # Customer Name + 12 months + Grand Total
        sheet.set_column(0, 0, 40)
        sheet.set_column(1, last_col, 15)

        sheet.merge_range(
            0, 0, 0, last_col,
            'Individual Customer Sales for Each Month-{0}'.format(self.year), title_fmt)

        applied = '   |   '.join(
            '{0}: {1}'.format(label, value) for label, value in data['applied_filters'])
        sheet.merge_range(1, 0, 1, last_col, applied, sub_fmt)

        for col, header in enumerate(['Customer Name'] + MONTH_LABELS + ['Grand Total']):
            sheet.write(2, col, header, header_fmt)

        row = 3
        for entry in data['rows']:
            sheet.write(row, 0, entry['partner_name'], text_fmt)
            for index, amount in enumerate(entry['months'], start=1):
                sheet.write(row, index, round(amount, 2), num_fmt)
            sheet.write(row, last_col, round(entry['grand_total'], 2), num_fmt)
            row += 1

        sheet.write(row, 0, 'Grand Total', total_text_fmt)
        for index, amount in enumerate(data['month_totals'], start=1):
            sheet.write(row, index, round(amount, 2), total_num_fmt)
        sheet.write(row, last_col, round(data['grand_total'], 2), total_num_fmt)

        sheet.freeze_panes(3, 1)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': 'Individual Customer Sales for Each Month',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=individual.customer.monthly.sales.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
