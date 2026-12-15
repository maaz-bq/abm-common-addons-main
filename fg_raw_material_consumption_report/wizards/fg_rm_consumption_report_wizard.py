# -*- coding: utf-8 -*-
import base64
import calendar
from datetime import date, datetime, timedelta
from io import BytesIO

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter


class FgRmConsumptionReportWizard(models.TransientModel):
    _name = 'fg.rm.consumption.report.wizard'
    _description = 'FG Raw Material Consumption Report'

    file_data = fields.Binary(string='Report File')
    date_mode = fields.Selection(
        [
            ('monthly', 'Monthly'),
            ('custom', 'Custom Date Range'),
        ],
        string='Date Type',
        required=True,
        default='monthly',
    )
    year = fields.Integer(
        string='Year',
        default=lambda self: fields.Date.context_today(self).year,
    )
    month = fields.Selection(
        [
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
        ],
        string='Month',
        default=lambda self: str(fields.Date.context_today(self).month),
    )
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        domain="[('usage', '=', 'internal'), ('state', '=', 'done')]",
        help='Leave empty to include all locations. Set a location to limit the report to that location.',
    )
    categ_ids = fields.Many2many(
        'product.category',
        'fg_rm_consumption_report_categ_rel',
        'wizard_id',
        'categ_id',
        string='Product Category',
        help='Leave empty to include all categories. Select one or more to limit raw materials to those categories and their children.',
    )
    product_ids = fields.Many2many(
        'product.product',
        'fg_rm_consumption_report_product_rel',
        'wizard_id',
        'product_id',
        string='Raw Materials',
    )

    @api.constrains('start_date', 'end_date', 'date_mode')
    def _check_custom_dates(self):
        for rec in self:
            if rec.date_mode != 'custom':
                continue
            if not rec.start_date or not rec.end_date:
                raise ValidationError(_('Start Date and End Date are required for Custom Date Range.'))
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def _get_date_range(self):
        self.ensure_one()
        if self.date_mode == 'monthly':
            if not self.year or not self.month:
                raise ValidationError(_('Year and Month are required for Monthly date type.'))
            month = int(self.month)
            last_day = calendar.monthrange(self.year, month)[1]
            return date(self.year, month, 1), date(self.year, month, last_day)
        return self.start_date, self.end_date

    def _get_previous_date_range(self, start_date, end_date):
        """Prior period for consume comparison."""
        self.ensure_one()
        if self.date_mode == 'monthly':
            if start_date.month == 1:
                prev_year, prev_month = start_date.year - 1, 12
            else:
                prev_year, prev_month = start_date.year, start_date.month - 1
            last_day = calendar.monthrange(prev_year, prev_month)[1]
            return date(prev_year, prev_month, 1), date(prev_year, prev_month, last_day)
        # Custom: equal-length window ending the day before start
        start_date = fields.Date.to_date(start_date)
        end_date = fields.Date.to_date(end_date)
        period_days = (end_date - start_date).days + 1
        prev_end = start_date - timedelta(days=1)
        prev_start = prev_end - timedelta(days=period_days - 1)
        return prev_start, prev_end

    def _sql_in_ids(self, ids):
        if not ids:
            return ''
        if len(ids) == 1:
            return '(%s)' % ids[0]
        return str(tuple(ids))

    def _location_stock_context(self):
        """qty_available: selected location, or all company internal stock if blank."""
        self.ensure_one()
        if self.location_id:
            return {
                'location': self.location_id.id,
                'compute_child': True,
            }
        return {'company_owned': True}

    def _location_sql_filter(self):
        """SQL fragment for Material Conversion location (empty = all locations)."""
        self.ensure_one()
        if self.location_id:
            return 'AND h.location_id = %s' % self.location_id.id
        return ''

    def _categ_sql_filter(self):
        """SQL fragment for RM product category (includes child categories)."""
        self.ensure_one()
        if not self.categ_ids:
            return ''
        categ_ids = self.env['product.category'].search([
            ('id', 'child_of', self.categ_ids.ids),
        ]).ids
        if not categ_ids:
            return 'AND 1=0'
        return 'AND rm_pt.categ_id IN %s' % self._sql_in_ids(categ_ids)

    def _rm_product_sql_filter(self):
        """SQL fragment for optional Raw Materials selection."""
        self.ensure_one()
        if self.product_ids:
            return 'AND rm.product_id IN %s' % self._sql_in_ids(self.product_ids.ids)
        return ''

    def _fetch_detail_rows(self, start_date, end_date):
        """Detail rows: FG x RM from done Material Conversion (consume = rm.qty).

        Multi-FG heads allocate each RM by FG qty share of the conversion.
        """
        self.ensure_one()
        location_filter = self._location_sql_filter()
        categ_filter = self._categ_sql_filter()
        rm_filter = self._rm_product_sql_filter()

        query = """
            SELECT
                h.date AS mo_date,
                h.location_id AS location_id,
                loc.name AS location_name,
                h.id AS mo_id,
                h.code AS mo_name,
                fg.id AS fg_line_id,
                fg.product_id AS fg_product_id,
                fg_pt.name AS fg_product_name,
                COALESCE(fg.qty, 0) AS fg_qty,
                fg_uom.name AS fg_uom,
                rm.product_id AS rm_product_id,
                rm_pt.name AS rm_product_name,
                COALESCE(rm_categ.complete_name, rm_categ.name, '') AS rm_categ_name,
                (
                    COALESCE(rm.qty, 0)
                    * CASE
                        WHEN COALESCE(fg_tot.total_fg_qty, 0) = 0 THEN 0
                        ELSE COALESCE(fg.qty, 0)::numeric / fg_tot.total_fg_qty
                      END
                ) AS rm_qty,
                (
                    COALESCE(rm.cost_amt, 0)
                    * CASE
                        WHEN COALESCE(fg_tot.total_fg_qty, 0) = 0 THEN 0
                        ELSE COALESCE(fg.qty, 0)::numeric / fg_tot.total_fg_qty
                      END
                ) AS rm_cost,
                rm_uom.name AS rm_uom
            FROM single_line_mo2_head h
            JOIN stock_location loc ON loc.id = h.location_id
            JOIN single_line_mo_fg_line fg ON fg.head_id = h.id
            JOIN product_product fg_pp ON fg_pp.id = fg.product_id
            JOIN product_template fg_pt ON fg_pt.id = fg_pp.product_tmpl_id
            JOIN uom_uom fg_uom ON fg_uom.id = fg_pt.uom_id
            JOIN single_line_mo_rm_line rm ON rm.head_id = h.id
            JOIN product_product rm_pp ON rm_pp.id = rm.product_id
            JOIN product_template rm_pt ON rm_pt.id = rm_pp.product_tmpl_id
            LEFT JOIN product_category rm_categ ON rm_categ.id = rm_pt.categ_id
            JOIN uom_uom rm_uom ON rm_uom.id = rm_pt.uom_id
            JOIN (
                SELECT head_id, SUM(COALESCE(qty, 0))::numeric AS total_fg_qty
                FROM single_line_mo_fg_line
                GROUP BY head_id
            ) fg_tot ON fg_tot.head_id = h.id
            WHERE h.state = 'done'
              AND h.date BETWEEN %s AND %s
              {location_filter}
              {categ_filter}
              {rm_filter}
            ORDER BY
                h.date,
                loc.name,
                fg_pt.name,
                h.code,
                rm_pt.name
        """.format(
            location_filter=location_filter,
            categ_filter=categ_filter,
            rm_filter=rm_filter,
        )

        self.env.cr.execute(query, (start_date, end_date))
        return self.env.cr.dictfetchall()

    def _fetch_rm_consume_totals(self, start_date, end_date):
        """Sum consume qty (rm.qty) per RM product for done Material Conversions."""
        self.ensure_one()
        location_filter = self._location_sql_filter()
        categ_filter = self._categ_sql_filter()
        rm_filter = self._rm_product_sql_filter()

        query = """
            SELECT
                rm.product_id AS rm_product_id,
                rm_pt.name AS rm_product_name,
                COALESCE(rm_categ.complete_name, rm_categ.name, '') AS rm_categ_name,
                rm_uom.name AS rm_uom,
                COALESCE(SUM(rm.qty), 0) AS consume_qty,
                COALESCE(SUM(rm.cost_amt), 0) AS consume_cost
            FROM single_line_mo2_head h
            JOIN single_line_mo_rm_line rm ON rm.head_id = h.id
            JOIN product_product rm_pp ON rm_pp.id = rm.product_id
            JOIN product_template rm_pt ON rm_pt.id = rm_pp.product_tmpl_id
            LEFT JOIN product_category rm_categ ON rm_categ.id = rm_pt.categ_id
            JOIN uom_uom rm_uom ON rm_uom.id = rm_pt.uom_id
            WHERE h.state = 'done'
              AND h.date BETWEEN %s AND %s
              {location_filter}
              {categ_filter}
              {rm_filter}
            GROUP BY rm.product_id, rm_pt.name, rm_categ.complete_name, rm_categ.name, rm_uom.name
        """.format(
            location_filter=location_filter,
            categ_filter=categ_filter,
            rm_filter=rm_filter,
        )

        self.env.cr.execute(query, (start_date, end_date))
        rows = self.env.cr.dictfetchall()
        return {
            row['rm_product_id']: {
                'rm_product_id': row['rm_product_id'],
                'rm_product_name': row['rm_product_name'],
                'rm_categ_name': row['rm_categ_name'],
                'rm_uom': row['rm_uom'],
                'consume_qty': float(row['consume_qty'] or 0.0),
                'consume_cost': float(row['consume_cost'] or 0.0),
            }
            for row in rows
        }

    def _stock_qty_at_date(self, product_ids, at_date):
        """On-hand qty per product at end of at_date."""
        if not product_ids:
            return {}
        at_date = fields.Date.to_date(at_date)
        to_dt = datetime.combine(at_date, datetime.strptime('23:59:59', '%H:%M:%S').time())
        ctx = dict(self._location_stock_context())
        ctx['to_date'] = fields.Datetime.to_string(to_dt)
        products = self.env['product.product'].browse(product_ids).with_context(**ctx)
        quantities = products._compute_quantities_dict(
            None, None, None, False, to_dt,
        )
        return {
            product_id: float(values.get('qty_available') or 0.0)
            for product_id, values in quantities.items()
        }

    def _build_summary_rows(self, start_date, end_date, prev_start, prev_end):
        """RM-level summary: opening/closing stock + current/previous consume."""
        self.ensure_one()
        current = self._fetch_rm_consume_totals(start_date, end_date)
        previous = self._fetch_rm_consume_totals(prev_start, prev_end)

        # Products that were consumed in either period, plus any wizard RM filter
        product_ids = set(current.keys()) | set(previous.keys())
        if self.product_ids:
            product_ids |= set(self.product_ids.ids)

        if not product_ids:
            return []

        # Opening = stock at end of day before period start; Closing = end of period
        opening_date = fields.Date.to_date(start_date) - timedelta(days=1)
        closing_date = fields.Date.to_date(end_date)
        product_id_list = list(product_ids)
        opening_map = self._stock_qty_at_date(product_id_list, opening_date)
        closing_map = self._stock_qty_at_date(product_id_list, closing_date)

        products = self.env['product.product'].browse(product_id_list)
        name_map = {p.id: p.display_name for p in products}
        uom_map = {p.id: p.uom_id.name for p in products}
        categ_map = {
            p.id: (p.categ_id.complete_name or p.categ_id.name or '')
            for p in products
        }

        # If category filter is set, drop products outside those category trees
        if self.categ_ids:
            allowed_categ_ids = set(self.env['product.category'].search([
                ('id', 'child_of', self.categ_ids.ids),
            ]).ids)
            product_categ_ids = {p.id: p.categ_id.id for p in products}
            product_ids = {
                pid for pid in product_ids
                if product_categ_ids.get(pid) in allowed_categ_ids
            }

        rows = []
        for product_id in product_ids:
            cur = current.get(product_id, {})
            prev = previous.get(product_id, {})
            current_qty = float(cur.get('consume_qty') or 0.0)
            previous_qty = float(prev.get('consume_qty') or 0.0)
            current_cost = float(cur.get('consume_cost') or 0.0)
            previous_cost = float(prev.get('consume_cost') or 0.0)
            opening_qty = float(opening_map.get(product_id) or 0.0)
            closing_qty = float(closing_map.get(product_id) or 0.0)

            if not any([current_qty, previous_qty, opening_qty, closing_qty, current_cost, previous_cost]):
                continue

            variance = current_qty - previous_qty
            if previous_qty:
                variance_pct = (variance / previous_qty) * 100.0
            else:
                variance_pct = None
            cost_variance = current_cost - previous_cost

            rows.append({
                'rm_product_id': product_id,
                'rm_product_name': (
                    cur.get('rm_product_name')
                    or prev.get('rm_product_name')
                    or name_map.get(product_id)
                    or ''
                ),
                'rm_categ_name': (
                    cur.get('rm_categ_name')
                    or prev.get('rm_categ_name')
                    or categ_map.get(product_id)
                    or ''
                ),
                'rm_uom': cur.get('rm_uom') or prev.get('rm_uom') or uom_map.get(product_id) or '',
                'opening_qty': opening_qty,
                'closing_qty': closing_qty,
                'current_consume': current_qty,
                'current_consume_cost': current_cost,
                'previous_consume': previous_qty,
                'previous_consume_cost': previous_cost,
                'variance': variance,
                'variance_pct': variance_pct,
                'cost_variance': cost_variance,
            })

        rows.sort(key=lambda r: (r['rm_categ_name'] or '', r['rm_product_name'] or ''))
        return rows

    def _format_date_label(self, value):
        return datetime.strptime(str(value), '%Y-%m-%d').strftime('%d-%b-%Y')

    def action_download_excel(self):
        self.ensure_one()
        start_date, end_date = self._get_date_range()
        prev_start, prev_end = self._get_previous_date_range(start_date, end_date)

        detail_rows = self._fetch_detail_rows(start_date, end_date)
        summary_rows = self._build_summary_rows(start_date, end_date, prev_start, prev_end)
        current_totals = self._fetch_rm_consume_totals(start_date, end_date)
        previous_totals = self._fetch_rm_consume_totals(prev_start, prev_end)

        start_label = self._format_date_label(start_date)
        end_label = self._format_date_label(end_date)
        prev_start_label = self._format_date_label(prev_start)
        prev_end_label = self._format_date_label(prev_end)
        file_name = 'FG Raw Material Consumption Report (%s - %s).xlsx' % (start_label, end_label)

        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)
        summary_sheet = workbook.add_worksheet('Summary')
        detail_sheet = workbook.add_worksheet('Details')

        fmt_title = workbook.add_format({
            'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bold': True, 'border': 1,
        })
        fmt_sub = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True, 'border': 1,
        })
        fmt_head = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bold': True, 'border': 1,
        })
        fmt_left = workbook.add_format({
            'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'border': 1,
        })
        fmt_center = workbook.add_format({
            'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'border': 1,
        })
        fmt_right = workbook.add_format({
            'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'border': 1, 'num_format': '#,##0.00',
        })

        # ---- Summary sheet ----
        summary_widths = [8, 40, 28, 10, 14, 14, 16, 18, 16, 18, 14, 12, 14]
        for idx, width in enumerate(summary_widths):
            summary_sheet.set_column(idx, idx, width)

        row = 0
        summary_sheet.merge_range(row, 0, row, 12, 'FG Raw Material Consumption Report - Summary', fmt_title)
        row += 1
        location_label = self.location_id.display_name if self.location_id else 'All Locations'
        categ_label = ', '.join(self.categ_ids.mapped('display_name')) if self.categ_ids else 'All Categories'
        summary_sheet.merge_range(
            row, 0, row, 12,
            'Location: %s | Category: %s | Current: %s to %s | Previous: %s to %s | Opening = stock at end of day before current start | Closing = stock at end of current period | Consume Cost = Material Conversion cost_amt'
            % (location_label, categ_label, start_label, end_label, prev_start_label, prev_end_label),
            fmt_sub,
        )
        row += 2

        summary_headers = [
            'Sl. No.',
            'Raw Material',
            'Product Category',
            'UoM',
            'Opening Qty',
            'Closing Qty',
            'Current Consume',
            'Current Consume Cost',
            'Previous Consume',
            'Previous Consume Cost',
            'Variance',
            'Variance %',
            'Cost Variance',
        ]
        for col, header in enumerate(summary_headers):
            summary_sheet.write(row, col, header, fmt_head)
        row += 1

        if summary_rows:
            for sl, line in enumerate(summary_rows, start=1):
                summary_sheet.write(row, 0, sl, fmt_center)
                summary_sheet.write(row, 1, line['rm_product_name'] or '', fmt_left)
                summary_sheet.write(row, 2, line.get('rm_categ_name') or '', fmt_left)
                summary_sheet.write(row, 3, line['rm_uom'] or '', fmt_center)
                summary_sheet.write(row, 4, float(line['opening_qty'] or 0.0), fmt_right)
                summary_sheet.write(row, 5, float(line['closing_qty'] or 0.0), fmt_right)
                summary_sheet.write(row, 6, float(line['current_consume'] or 0.0), fmt_right)
                summary_sheet.write(row, 7, float(line['current_consume_cost'] or 0.0), fmt_right)
                summary_sheet.write(row, 8, float(line['previous_consume'] or 0.0), fmt_right)
                summary_sheet.write(row, 9, float(line['previous_consume_cost'] or 0.0), fmt_right)
                summary_sheet.write(row, 10, float(line['variance'] or 0.0), fmt_right)
                if line['variance_pct'] is None:
                    summary_sheet.write(row, 11, '—', fmt_center)
                else:
                    summary_sheet.write(row, 11, float(line['variance_pct']), fmt_right)
                summary_sheet.write(row, 12, float(line['cost_variance'] or 0.0), fmt_right)
                row += 1
        else:
            summary_sheet.merge_range(row, 0, row, 12, 'No data found for the selected filters.', fmt_left)

        # ---- Details sheet ----
        detail_widths = [8, 14, 28, 36, 12, 10, 36, 28, 12, 14, 16, 18, 16, 18, 10, 18]
        for idx, width in enumerate(detail_widths):
            detail_sheet.set_column(idx, idx, width)

        row = 0
        detail_sheet.merge_range(row, 0, row, 15, 'FG Raw Material Consumption Report - Details', fmt_title)
        row += 1
        detail_sheet.merge_range(
            row, 0, row, 15,
            'Location: %s | Category: %s | Current: %s to %s | Previous: %s to %s | Current/Previous Consume = RM period totals (same values repeat per conversion line)'
            % (location_label, categ_label, start_label, end_label, prev_start_label, prev_end_label),
            fmt_sub,
        )
        row += 2

        detail_headers = [
            'Sl. No.',
            'Date',
            'Location',
            'Finished Product',
            'FG Qty',
            'FG UoM',
            'Raw Material',
            'Product Category',
            'RM Qty',
            'RM Cost',
            'Current Consume',
            'Current Consume Cost',
            'Previous Consume',
            'Previous Consume Cost',
            'RM UoM',
            'Conversion Ref',
        ]
        for col, header in enumerate(detail_headers):
            detail_sheet.write(row, col, header, fmt_head)
        row += 1

        if detail_rows:
            for sl, line in enumerate(detail_rows, start=1):
                mo_date = line.get('mo_date')
                if mo_date:
                    mo_date = self._format_date_label(mo_date)
                else:
                    mo_date = ''
                rm_id = line.get('rm_product_id')
                cur_tot = current_totals.get(rm_id, {})
                prev_tot = previous_totals.get(rm_id, {})
                detail_sheet.write(row, 0, sl, fmt_center)
                detail_sheet.write(row, 1, mo_date, fmt_center)
                detail_sheet.write(row, 2, line.get('location_name') or '', fmt_left)
                detail_sheet.write(row, 3, line.get('fg_product_name') or '', fmt_left)
                detail_sheet.write(row, 4, float(line.get('fg_qty') or 0.0), fmt_right)
                detail_sheet.write(row, 5, line.get('fg_uom') or '', fmt_center)
                detail_sheet.write(row, 6, line.get('rm_product_name') or '', fmt_left)
                detail_sheet.write(row, 7, line.get('rm_categ_name') or '', fmt_left)
                detail_sheet.write(row, 8, float(line.get('rm_qty') or 0.0), fmt_right)
                detail_sheet.write(row, 9, float(line.get('rm_cost') or 0.0), fmt_right)
                detail_sheet.write(row, 10, float(cur_tot.get('consume_qty') or 0.0), fmt_right)
                detail_sheet.write(row, 11, float(cur_tot.get('consume_cost') or 0.0), fmt_right)
                detail_sheet.write(row, 12, float(prev_tot.get('consume_qty') or 0.0), fmt_right)
                detail_sheet.write(row, 13, float(prev_tot.get('consume_cost') or 0.0), fmt_right)
                detail_sheet.write(row, 14, line.get('rm_uom') or '', fmt_center)
                detail_sheet.write(row, 15, line.get('mo_name') or '', fmt_left)
                row += 1
        else:
            detail_sheet.merge_range(row, 0, row, 15, 'No data found for the selected filters.', fmt_left)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.b64encode(file_pointer.read())})
        file_pointer.close()

        return {
            'type': 'ir.actions.act_url',
            'url': (
                '/web/binary/download_document?model=fg.rm.consumption.report.wizard'
                '&field=file_data&id=%s&filename=%s' % (self.id, file_name)
            ),
            'target': 'self',
        }
