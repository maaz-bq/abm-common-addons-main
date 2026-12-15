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

REPORT_TITLE = 'Targeted Sales Vs Actual Sales (Variance & Achievement)'
# The title's ampersand would terminate the download URL's query string, so the
# downloaded file keeps a shorter name.
REPORT_FILE_NAME = 'Targeted Sales Vs Actual Sales'

MONTH_LABELS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]

# Month-bucketed variant of the achievement SQL used by the Sales Person Wise
# Target Vs Achievement report: posted customer invoices, with the territory
# restriction replaced by this wizard's customer filters.
_MONTHLY_SALES_SQL = """
    SELECT EXTRACT(MONTH FROM amv.invoice_date)::int AS month,
           COALESCE(SUM(amv.amount_total), 0.0) AS achievement
    FROM account_move amv
    JOIN res_partner rp ON rp.id = amv.partner_id
    WHERE amv.state = 'posted'
      AND amv.type = 'out_invoice'
      AND DATE(amv.invoice_date) BETWEEN %(start_date)s AND %(end_date)s
      AND rp.customer_rank > 0
      {partner_filter}
      {partner_type_filter}
    GROUP BY 1
    ORDER BY 1
"""


class TargetedVsActualSalesWizard(models.TransientModel):
    _name = 'targeted.vs.actual.sales.wizard'
    _description = REPORT_TITLE

    file_data = fields.Binary(string='Targeted Sales Vs Actual Sales')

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

    # ----- helpers -----------------------------------------------------------

    def _get_month_windows(self):
        """[(month_number, first_day, last_day)] for every month of the year."""
        self.ensure_one()
        return [
            (month, date(self.year, month, 1),
             date(self.year, month, calendar.monthrange(self.year, month)[1]))
            for month in range(1, 13)
        ]

    def _get_territory_ids(self):
        """Sales Territory of the selected customer, or ``None``.

        Targets are defined per territory and have no customer-type split, so
        Customer Type never reaches this method: it filters Sales Amount only.
        A specific Customer still maps to that customer's territory.
        ``None`` means every target line counts. An empty list means the
        selected customer carries no territory, so no target can apply.
        """
        self.ensure_one()
        if not self.partner_id:
            return None
        return self.partner_id.sale_territory_id.ids

    def _get_monthly_sales(self):
        """{month_number: posted customer invoice total} for the year."""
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

        self.env.cr.execute(_MONTHLY_SALES_SQL.format(
            partner_filter=partner_filter,
            partner_type_filter=partner_type_filter,
        ), params)
        return {row['month']: row['achievement'] or 0.0
                for row in self.env.cr.dictfetchall()}

    def _get_monthly_targets(self):
        """{month_number: (target_amount, 'REF, REF')} for the year.

        A target header belongs to a month when its period overlaps that month,
        so a header spanning several months contributes its full amount to each
        of them. Only headers that actually carry a line after the territory
        filter are summed and named.
        """
        self.ensure_one()
        result = {month: (0.0, '') for month in range(1, 13)}

        territory_ids = self._get_territory_ids()
        if territory_ids is not None and not territory_ids:
            return result

        domain = [
            ('target_type', '=', 'sales'),
            ('state', 'in', ('active', 'closed')),
            ('date_start', '<=', date(self.year, 12, 31)),
            ('date_end', '>=', date(self.year, 1, 1)),
        ]
        if territory_ids is not None:
            domain += [('leaf_zone_id', 'in', territory_ids)]
        groups = self.env['sales.zone.target.line'].sudo().read_group(
            domain, ['target_amount'], ['target_id'])

        amount_by_target = {
            group['target_id'][0]: group['target_amount'] or 0.0
            for group in groups if group['target_id']
        }
        targets = self.env['sales.zone.target'].sudo().browse(
            list(amount_by_target))

        for month, month_start, month_end in self._get_month_windows():
            amount = 0.0
            names = []
            for target in targets:
                if target.date_start > month_end or target.date_end < month_start:
                    continue
                amount += amount_by_target[target.id]
                if target.name:
                    names.append(target.name)
            result[month] = (amount, ', '.join(sorted(names)))
        return result

    @staticmethod
    def _percentage(target, achievement):
        """Achievement as a percentage of target, or None when there is no target."""
        if not target:
            return None
        return (achievement / target) * 100.0

    # ----- data dict ---------------------------------------------------------

    def _build_report_data(self):
        self.ensure_one()
        sales_by_month = self._get_monthly_sales()
        targets_by_month = self._get_monthly_targets()

        rows = []
        for month in range(1, 13):
            target, reference = targets_by_month[month]
            achievement = sales_by_month.get(month, 0.0)
            rows.append({
                'month_label': MONTH_LABELS[month - 1],
                'target': target,
                'reference': reference,
                'achievement': achievement,
                'percentage': self._percentage(target, achievement),
                'variance': target - achievement,
            })

        total_target = sum(row['target'] for row in rows)
        total_achievement = sum(row['achievement'] for row in rows)
        return {
            'rows': rows,
            'grand_total': {
                'target': total_target,
                'achievement': total_achievement,
                'percentage': self._percentage(total_target, total_achievement),
                'variance': total_target - total_achievement,
            },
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

        file_name = '%s (%s).xlsx' % (REPORT_FILE_NAME, self.year)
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
            'num_format': '#,##0.00;(#,##0.00)'})
        num_fmt.set_border()
        pct_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter',
            'num_format': '0.00"%"'})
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
            'bg_color': '#FFE699', 'num_format': '0.00"%"'})
        total_pct_fmt.set_border()

        sheet = workbook.add_worksheet('Target Vs Actual Sales')

        last_col = 5  # Month, Sales Target, Reference, Sales Amount, % Ach., Variance
        sheet.set_column(0, 0, 16)
        sheet.set_column(1, 1, 18)
        sheet.set_column(2, 2, 38)
        sheet.set_column(3, 3, 18)
        sheet.set_column(4, 4, 12)
        sheet.set_column(5, 5, 18)

        sheet.merge_range(
            0, 0, 0, last_col,
            '{0}-{1}'.format(REPORT_TITLE, self.year), title_fmt)

        applied = '   |   '.join(
            '{0}: {1}'.format(label, value) for label, value in data['applied_filters'])
        sheet.merge_range(1, 0, 1, last_col, applied, sub_fmt)

        headers = [
            'Month', 'Sales Target', 'Sales Target Reference',
            'Sales Amount', '% Ach.', 'Variance',
        ]
        for col, header in enumerate(headers):
            sheet.write(2, col, header, header_fmt)

        row = 3
        for entry in data['rows']:
            sheet.write(row, 0, entry['month_label'], text_fmt)
            sheet.write(row, 1, round(entry['target'], 2), num_fmt)
            sheet.write(row, 2, entry['reference'], text_fmt)
            sheet.write(row, 3, round(entry['achievement'], 2), num_fmt)
            if entry['percentage'] is None:
                sheet.write(row, 4, '', pct_fmt)
            else:
                sheet.write(row, 4, round(entry['percentage'], 2), pct_fmt)
            sheet.write(row, 5, round(entry['variance'], 2), num_fmt)
            row += 1

        grand_total = data['grand_total']
        sheet.write(row, 0, 'Grand Total', total_text_fmt)
        sheet.write(row, 1, round(grand_total['target'], 2), total_num_fmt)
        sheet.write(row, 2, '', total_text_fmt)
        sheet.write(row, 3, round(grand_total['achievement'], 2), total_num_fmt)
        if grand_total['percentage'] is None:
            sheet.write(row, 4, '', total_pct_fmt)
        else:
            sheet.write(row, 4, round(grand_total['percentage'], 2), total_pct_fmt)
        sheet.write(row, 5, round(grand_total['variance'], 2), total_num_fmt)

        sheet.freeze_panes(3, 1)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': REPORT_TITLE,
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=targeted.vs.actual.sales.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
