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

COST_HEAD_COLUMNS = [
    ('material_cost', 'Material Cost'),
    ('labour', 'Labour'),
    ('other_cost', 'Other Cost'),
    ('overhead', 'Overhead'),
    ('tax', 'TAX'),
    ('vat', 'VAT'),
]

EXTRA_COST_TYPE_MAP = {
    'labour': 'labour',
    'other': 'other_cost',
    'overhead': 'overhead',
    'tax': 'tax',
    'vat': 'vat',
}


class ProjectCostSummaryReportWizard(models.TransientModel):
    _name = 'project.cost.summary.report.wizard'
    _description = 'Project Cost Report Summary (by Projects)'

    file_data = fields.Binary(string='Project Cost Report Summary')
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(
        string='End Date', required=True, default=fields.Date.context_today)
    src_location_id = fields.Many2one(
        'stock.location', string='Source Location',
        domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")
    dest_location_ids = fields.Many2many(
        'stock.location',
        'pcsrw_dest_location_rel', 'wizard_id', 'location_id',
        string='Project Location',
        domain="[('type', '=', 'project'), ('state', '=', 'done')]",
        help='Leave empty to include all project locations.')

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def _resolve_source_locations(self):
        self.ensure_one()
        if self.src_location_id:
            locs = self.src_location_id
            name = self.src_location_id.name
        else:
            locs = self.env['stock.location'].search([
                ('usage', '=', 'internal'), ('state', '=', 'done'),
            ])
            name = _('All')
            if not locs:
                raise ValidationError(_('There is no Source Location set.'))
        return locs, name

    def _resolve_project_locations(self):
        self.ensure_one()
        if self.dest_location_ids:
            locs = self.dest_location_ids
            name = ', '.join(locs.mapped('name'))
        else:
            locs = self.env['stock.location'].search([
                ('type', '=', 'project'), ('state', '=', 'done'),
            ])
            name = _('All')
            if not locs:
                raise ValidationError(_('There is no Project Location set.'))
        return locs, name

    def _location_sql_tuple(self, locations):
        ids = tuple(locations.ids)
        if len(ids) == 1:
            return '(%s)' % ids[0]
        return str(ids)

    def _fetch_material_cost_by_project(self, start_date, end_date, src_ids_sql, dest_ids_sql):
        query = """
            SELECT
                tbl3.location_dest_id,
                SUM(tbl3.line_cost) AS material_cost
            FROM (
                SELECT
                    tbl1.location_dest_id,
                    SUM(
                        (tbl1.qty - COALESCE(return_data.return_qty, 0))
                        * COALESCE(tbl1.cost_price, tbl1.cost_price_old)
                    ) AS line_cost
                FROM (
                    SELECT
                        sm.id,
                        sm.location_dest_id,
                        COALESCE(sm.product_uom_qty, 0) AS qty,
                        (
                            COALESCE(sm.cost_price, 0) + COALESCE(sm.other_cost, 0)
                        ) AS cost_price_old,
                        SUM(accmvln.debit) / NULLIF(sm.product_uom_qty, 0) AS cost_price
                    FROM
                        stock_move sm
                        LEFT JOIN account_move accm ON sm.id = accm.stock_move_id
                        LEFT JOIN account_move_line accmvln ON accm.id = accmvln.move_id
                    WHERE
                        sm.state = 'done'
                        AND DATE(sm.date) BETWEEN %s AND %s
                        AND sm.location_id IN {src}
                        AND sm.location_dest_id IN {dest}
                    GROUP BY
                        sm.id,
                        sm.location_dest_id,
                        sm.product_uom_qty,
                        sm.cost_price,
                        sm.other_cost
                ) AS tbl1
                LEFT JOIN (
                    SELECT
                        sm_return.origin_returned_move_id,
                        COALESCE(SUM(sm_return.product_uom_qty), 0) AS return_qty
                    FROM
                        stock_move sm_return
                    WHERE
                        sm_return.state = 'done'
                        AND DATE(sm_return.date) BETWEEN %s AND %s
                    GROUP BY
                        sm_return.origin_returned_move_id
                ) AS return_data ON tbl1.id = return_data.origin_returned_move_id
                GROUP BY
                    tbl1.location_dest_id,
                    tbl1.id,
                    tbl1.qty,
                    tbl1.cost_price,
                    tbl1.cost_price_old,
                    return_data.return_qty
            ) AS tbl3
            GROUP BY
                tbl3.location_dest_id
        """.format(src=src_ids_sql, dest=dest_ids_sql)
        self.env.cr.execute(query, (start_date, end_date, start_date, end_date))
        return {row['location_dest_id']: row['material_cost'] or 0.0
                for row in self.env.cr.dictfetchall()}

    def _fetch_extra_cost_by_project(self, start_date, end_date, dest_ids_sql):
        query = """
            SELECT
                amvl.location_id AS location_dest_id,
                acc.project_extra_cost_category AS cost_type,
                SUM(amvl.debit - amvl.credit) AS balance
            FROM
                account_move amv
                JOIN account_move_line amvl ON amvl.move_id = amv.id
                JOIN account_account acc ON acc.id = amvl.account_id
            WHERE
                amv.state = 'posted'
                AND DATE(amv.date) >= %s
                AND DATE(amv.date) <= %s
                AND acc.project_extra_cost_category IN (
                    'overhead', 'labour', 'vat', 'tax', 'other'
                )
                AND amvl.location_id IN {dest}
            GROUP BY
                amvl.location_id,
                acc.project_extra_cost_category
        """.format(dest=dest_ids_sql)
        self.env.cr.execute(query, (start_date, end_date))
        result = {}
        for row in self.env.cr.dictfetchall():
            loc_id = row['location_dest_id']
            if not loc_id:
                continue
            col_key = EXTRA_COST_TYPE_MAP.get(row['cost_type'])
            if not col_key:
                continue
            result.setdefault(loc_id, {})
            result[loc_id][col_key] = (result[loc_id].get(col_key, 0.0) +
                                       (row['balance'] or 0.0))
        return result

    def _build_report_rows(self):
        self.ensure_one()
        src_locs, src_name = self._resolve_source_locations()
        dest_locs, dest_filter_name = self._resolve_project_locations()
        src_sql = self._location_sql_tuple(src_locs)
        dest_sql = self._location_sql_tuple(dest_locs)

        material_by_loc = self._fetch_material_cost_by_project(
            self.start_date, self.end_date, src_sql, dest_sql)
        extra_by_loc = self._fetch_extra_cost_by_project(
            self.start_date, self.end_date, dest_sql)

        location_ids = set(material_by_loc.keys()) | set(extra_by_loc.keys())
        if self.dest_location_ids:
            location_ids |= set(self.dest_location_ids.ids)

        if not location_ids:
            return {
                'rows': [],
                'src_loc_name': src_name,
                'dest_loc_name': dest_filter_name,
            }

        loc_records = self.env['stock.location'].browse(list(location_ids)).exists()
        loc_records = loc_records.sorted(key=lambda l: (l.name or '', l.id))

        rows = []
        for loc in loc_records:
            extra = extra_by_loc.get(loc.id, {})
            values = {
                'location_id': loc.id,
                'location_name': loc.name,
                'material_cost': material_by_loc.get(loc.id, 0.0),
                'labour': extra.get('labour', 0.0),
                'other_cost': extra.get('other_cost', 0.0),
                'overhead': extra.get('overhead', 0.0),
                'tax': extra.get('tax', 0.0),
                'vat': extra.get('vat', 0.0),
            }
            values['grand_total'] = sum(values[key] for key, _label in COST_HEAD_COLUMNS)
            if self.dest_location_ids or any(values[key] for key, _label in COST_HEAD_COLUMNS):
                rows.append(values)

        return {
            'rows': rows,
            'src_loc_name': src_name,
            'dest_loc_name': dest_filter_name,
        }

    def download_excel(self):
        self.ensure_one()
        report = self._build_report_rows()
        start_label = datetime.strptime(str(self.start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_label = datetime.strptime(str(self.end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = 'Project Cost Report Summary (by Projects).xlsx'
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer, {'in_memory': True})

        title_fmt = workbook.add_format({'font_size': 14, 'align': 'center', 'bold': True, 'border': 1})
        meta_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True, 'border': 1})
        meta_right_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True, 'border': 1})
        head_fmt = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True, 'border': 1})
        text_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'border': 1})
        num_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'border': 1, 'num_format': '#,##0.00'})
        total_fmt = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True, 'border': 1, 'num_format': '#,##0.00'})

        sheet = workbook.add_worksheet('Project Cost Summary')
        # Col 0 = Location; cols 1..n = cost heads; col n+1 = Grand Total
        last_col = len(COST_HEAD_COLUMNS) + 1
        grand_total_col = last_col

        sheet.merge_range(0, 0, 1, last_col, 'Project Cost Report Summary (by Projects)', title_fmt)
        sheet.merge_range(2, 0, 2, last_col // 2, 'Start Date: %s' % start_label, meta_fmt)
        sheet.merge_range(3, 0, 3, last_col // 2, 'End Date: %s' % end_label, meta_fmt)
        sheet.merge_range(2, last_col // 2 + 1, 2, last_col,
                          'Source Location: %s' % report['src_loc_name'], meta_right_fmt)
        sheet.merge_range(3, last_col // 2 + 1, 3, last_col,
                          'Project Location: %s' % report['dest_loc_name'], meta_right_fmt)

        head_row = 5
        sheet.write(head_row, 0, 'Location', head_fmt)
        for col_idx, (_key, label) in enumerate(COST_HEAD_COLUMNS, start=1):
            sheet.write(head_row, col_idx, label, head_fmt)
        sheet.write(head_row, grand_total_col, 'Grand Total', head_fmt)

        sheet.set_column(0, 0, 45)
        for col_idx in range(1, last_col + 1):
            sheet.set_column(col_idx, col_idx, 16)

        row_idx = head_row + 1
        totals = {key: 0.0 for key, _label in COST_HEAD_COLUMNS}
        totals['grand_total'] = 0.0

        for line in report['rows']:
            sheet.write(row_idx, 0, line['location_name'] or '', text_fmt)
            for col_idx, (key, _label) in enumerate(COST_HEAD_COLUMNS, start=1):
                sheet.write_number(row_idx, col_idx, round(line[key], 2), num_fmt)
                totals[key] += line[key]
            sheet.write_number(row_idx, grand_total_col, round(line['grand_total'], 2), num_fmt)
            totals['grand_total'] += line['grand_total']
            row_idx += 1

        sheet.write(row_idx, 0, 'Total', head_fmt)
        for col_idx, (key, _label) in enumerate(COST_HEAD_COLUMNS, start=1):
            sheet.write_number(row_idx, col_idx, round(totals[key], 2), total_fmt)
        sheet.write_number(row_idx, grand_total_col, round(totals['grand_total'], 2), total_fmt)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': file_name,
            'type': 'ir.actions.act_url',
            'url': (
                '/web/binary/download_document?model=project.cost.summary.report.wizard'
                '&field=file_data&id=%s&filename=%s' % (self.id, file_name)
            ),
            'target': 'self',
        }
