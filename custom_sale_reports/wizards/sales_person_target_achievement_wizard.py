# -*- coding: utf-8 -*-
import base64
import math
from datetime import date
from io import BytesIO

from dateutil.relativedelta import relativedelta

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
]

# zone_level -> (sale.territory field used to restrict rows, comodel)
ZONE_FIELD_MAP = {
    'country': ('country_id', 'res.country'),
    'cluster': ('sale_cluster_id', 'sale.cluster'),
    'division': ('sale_division_id', 'sale.division'),
    'region': ('sale_region_id', 'sale.region'),
    'area': ('sale_area_id', 'sale.area'),
    'territory': ('id', 'sale.territory'),
}

# zone_level -> designation role owning that level
ZONE_LEVEL_ROLE = {
    'country': 'gm',
    'cluster': 'agm',
    'division': 'dsm',
    'region': 'rsm',
    'area': 'asm',
    'territory': 'so',
}

ROLE_SEQUENCE = ['gm', 'agm', 'dsm', 'rsm', 'asm', 'so']

ROLE_LABELS = {
    'gm': 'GM',
    'agm': 'AGM',
    'dsm': 'DSM',
    'rsm': 'RSM',
    'asm': 'ASM',
    'so': 'SO',
}

# role -> (sale.territory ancestor field or None for the territory itself,
#          hr.employee field on that zone record)
ROLE_EMPLOYEE_PATH = {
    'gm': ('country_id', 'gm_employee_id'),
    'agm': ('sale_cluster_id', 'agm_employee_id'),
    'dsm': ('sale_division_id', 'dsm_employee_id'),
    'rsm': ('sale_region_id', 'rsm_employee_id'),
    'asm': ('sale_area_id', 'asm_employee_id'),
    'so': (None, 'so_employee_id'),
}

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

PERIOD_SIZES = [
    (str(size), '%d Month%s' % (size, '' if size == 1 else 's'))
    for size in range(1, 13)
]

_ACHIEVEMENT_SQL = """
    SELECT rp.sale_territory_id AS zone_id,
           COALESCE(SUM(amv.amount_total), 0.0) AS achievement
    FROM account_move amv
    JOIN res_partner rp ON rp.id = amv.partner_id
    WHERE amv.state = 'posted'
      AND amv.type = 'out_invoice'
      AND DATE(amv.invoice_date) BETWEEN %(date_start)s AND %(date_end)s
      AND rp.sale_territory_id IN %(zone_ids)s
    GROUP BY rp.sale_territory_id
"""


class SalesPersonTargetAchievementWizard(models.TransientModel):
    _name = 'sales.person.target.achievement.wizard'
    _description = 'Sales Person Wise Target Vs Achievement with Variance'

    file_data = fields.Binary(string='Target Vs Achievement Report')

    zone_level = fields.Selection(
        ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'sptaw_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'sptaw_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'sptaw_division_rel', 'wizard_id', 'division_id',
        string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'sptaw_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'sptaw_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'sptaw_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Territories')

    period_size = fields.Selection(
        PERIOD_SIZES, string='Period Size', required=True, default='1',
        help='Number of months aggregated into a single column group.')
    year = fields.Integer(
        string='Year', required=True, default=lambda self: fields.Date.context_today(self).year)
    month_from = fields.Selection(
        MONTH_SELECTION, string='Month From', required=True,
        default=lambda self: str(fields.Date.context_today(self).month),
        help='First month. Jan means the period starts on 1 January.')
    month_to = fields.Selection(
        MONTH_SELECTION, string='Month To', required=True,
        default=lambda self: str(fields.Date.context_today(self).month),
        help='Last month. Jan means the period ends on 31 January.')

    date_from = fields.Date(
        string='Date From', compute='_compute_dates', readonly=True,
        help='First day of Month From.')
    date_to = fields.Date(
        string='Date To', compute='_compute_dates', readonly=True,
        help='Last day of Month To.')
    bucket_count = fields.Integer(
        string='Number of Columns', compute='_compute_dates', readonly=True,
        help='Number of period column groups produced by the selected range.')

    @api.depends('year', 'month_from', 'month_to', 'period_size')
    def _compute_dates(self):
        for rec in self:
            rec.date_from = False
            rec.date_to = False
            rec.bucket_count = 0
            if not (rec.year and rec.month_from and rec.month_to):
                continue
            month_from = int(rec.month_from)
            month_to = int(rec.month_to)
            if month_to < month_from:
                continue
            start = date(rec.year, month_from, 1)
            end = date(rec.year, month_to, 1) + relativedelta(months=1, days=-1)
            size = int(rec.period_size or '1')
            rec.date_from = start
            rec.date_to = end
            rec.bucket_count = int(math.ceil((month_to - month_from + 1) / float(size)))

    @api.constrains('year', 'month_from', 'month_to')
    def _check_dates(self):
        for rec in self:
            if rec.year and not (1900 <= rec.year <= 2999):
                raise ValidationError(_('Please enter a valid four digit Year.'))
            if rec.month_from and rec.month_to and int(rec.month_to) < int(rec.month_from):
                raise ValidationError(_('Month From cannot be greater than Month To.'))

    @api.onchange('zone_level')
    def _onchange_zone_level(self):
        self.country_ids = False
        self.cluster_ids = False
        self.division_ids = False
        self.region_ids = False
        self.area_ids = False
        self.territory_ids = False

    # ----- helpers -----------------------------------------------------------

    def _get_zone_field(self):
        return ZONE_FIELD_MAP[self.zone_level][0]

    def _get_selected_zone_records(self):
        """Recordset of selected zone records on the wizard, or empty if none selected."""
        zone_field_to_m2m = {
            'country': self.country_ids,
            'cluster': self.cluster_ids,
            'division': self.division_ids,
            'region': self.region_ids,
            'area': self.area_ids,
            'territory': self.territory_ids,
        }
        return zone_field_to_m2m[self.zone_level]

    def _get_role_columns(self):
        """Roles shown as identity columns: the selected level and every level below."""
        role = ZONE_LEVEL_ROLE[self.zone_level]
        return ROLE_SEQUENCE[ROLE_SEQUENCE.index(role):]

    @staticmethod
    def _role_employee_name(territory, role):
        zone_field, employee_field = ROLE_EMPLOYEE_PATH[role]
        zone_record = territory if zone_field is None else territory[zone_field]
        if not zone_record:
            return ''
        return zone_record[employee_field].name or ''

    def _joined_role_names(self, territories, role):
        names = []
        for territory in territories:
            name = self._role_employee_name(territory, role)
            if name and name not in names:
                names.append(name)
        return ', '.join(names)

    @staticmethod
    def _group_by_salesperson(territories):
        """[(employee, [territory, ...])], one entry per Sales Officer.

        Territories with no Sales Officer collapse into a single entry so their
        figures stay visible rather than being silently dropped.
        """
        grouped = {}
        for territory in territories:
            employee = territory.so_employee_id
            entry = grouped.setdefault(
                employee.id or 0, {'employee': employee, 'territories': []})
            entry['territories'].append(territory)
        return [(entry['employee'], entry['territories']) for entry in grouped.values()]

    def _get_territories(self):
        """Sales territories the report covers; all of them when nothing is selected."""
        self.ensure_one()
        Territory = self.env['sale.territory']
        selected = self._get_selected_zone_records()
        if not selected:
            return Territory.search([])
        return Territory.search([(self._get_zone_field(), 'in', selected.ids)])

    def _get_buckets(self):
        """List of bucket dicts covering the selected months.

        A bucket of ``period_size`` months starts on the first day of its first
        month and ends on the last day of its final month. The last bucket is
        shorter when the range is not an exact multiple of ``period_size``.
        """
        self.ensure_one()
        month_from = int(self.month_from)
        month_to = int(self.month_to)
        size = int(self.period_size or '1')
        total_months = month_to - month_from + 1
        first_start = date(self.year, month_from, 1)

        buckets = []
        for index in range(int(math.ceil(total_months / float(size)))):
            months_in_bucket = min(size, total_months - index * size)
            start = first_start + relativedelta(months=index * size)
            end = start + relativedelta(months=months_in_bucket, days=-1)
            buckets.append({
                'date_start': start,
                'date_end': end,
                'label': '{0} - {1}'.format(
                    start.strftime('%d %b %Y'), end.strftime('%d %b %Y')),
                'short_label': start.strftime('%b-%y'),
            })
        return buckets

    def _get_target_map(self, territories, bucket):
        """{territory_id: target_amount} for target headers overlapping the bucket."""
        self.ensure_one()
        if not territories:
            return {}
        domain = [
            ('target_type', '=', 'sales'),
            ('state', 'in', ('active', 'closed')),
            ('date_start', '<=', bucket['date_end']),
            ('date_end', '>=', bucket['date_start']),
            ('leaf_zone_id', 'in', territories.ids),
        ]
        groups = self.env['sales.zone.target.line'].sudo().read_group(
            domain, ['target_amount'], ['leaf_zone_id'])
        return {
            group['leaf_zone_id'][0]: group['target_amount'] or 0.0
            for group in groups if group['leaf_zone_id']
        }

    def _get_achievement_map(self, territories, bucket):
        """{territory_id: posted customer invoice total} for the bucket period."""
        self.ensure_one()
        zone_ids = tuple(territories.ids) or (0,)
        params = {
            'date_start': bucket['date_start'],
            'date_end': bucket['date_end'],
            'zone_ids': zone_ids,
        }
        self.env.cr.execute(_ACHIEVEMENT_SQL, params)
        return {row['zone_id']: row['achievement'] or 0.0
                for row in self.env.cr.dictfetchall()}

    @staticmethod
    def _percentage(target, achievement):
        if not target:
            return 0.0
        return (achievement / target) * 100.0

    # ----- data dict ---------------------------------------------------------

    def _build_report_data(self):
        self.ensure_one()
        territories = self._get_territories()
        buckets = self._get_buckets()
        roles = self._get_role_columns()

        target_maps = []
        achievement_maps = []
        for bucket in buckets:
            target_maps.append(self._get_target_map(territories, bucket))
            achievement_maps.append(self._get_achievement_map(territories, bucket))

        rows = []
        for _employee, group in self._group_by_salesperson(territories):
            cells = []
            for index, _bucket in enumerate(buckets):
                target = sum(target_maps[index].get(t.id, 0.0) for t in group)
                achievement = sum(achievement_maps[index].get(t.id, 0.0) for t in group)
                cells.append({
                    'target': target,
                    'achievement': achievement,
                    'percentage': self._percentage(target, achievement),
                    'variance': target - achievement,
                })
            rows.append({
                'territory_names': ', '.join(t.display_name or '' for t in group),
                'roles': {role: self._joined_role_names(group, role) for role in roles},
                'cells': cells,
            })

        rows.sort(key=lambda r: tuple(
            [(r['roles'][role] or '').lower() for role in roles]
            + [(r['territory_names'] or '').lower()]))

        grand_total = []
        for index, _bucket in enumerate(buckets):
            target = sum(row['cells'][index]['target'] for row in rows)
            achievement = sum(row['cells'][index]['achievement'] for row in rows)
            grand_total.append({
                'target': target,
                'achievement': achievement,
                'percentage': self._percentage(target, achievement),
                'variance': target - achievement,
            })

        return {
            'roles': roles,
            'buckets': buckets,
            'rows': rows,
            'grand_total': grand_total,
            'zone_level_label': dict(ZONE_LEVELS)[self.zone_level],
            'applied_filters': self._applied_filters_labels(),
        }

    def _applied_filters_labels(self):
        self.ensure_one()
        out = []
        selected = self._get_selected_zone_records()
        if selected:
            out.append((dict(ZONE_LEVELS)[self.zone_level],
                        ', '.join(selected.mapped('display_name'))))
        return out

    # ----- buttons -----------------------------------------------------------

    def download_excel(self):
        self.ensure_one()
        data = self._build_report_data()
        buckets = data['buckets']
        roles = data['roles']

        start_str = self.date_from.strftime('%d-%b-%Y')
        end_str = self.date_to.strftime('%d-%b-%Y')
        file_name = 'Sales Person Wise Target Vs Achievement with Variance (%s - %s).xlsx' % (
            start_str, end_str)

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
            'bg_color': '#FFE699', 'num_format': '#,##0.00'})
        total_num_fmt.set_border()
        total_pct_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '0.00"%"'})
        total_pct_fmt.set_border()

        sheet = workbook.add_worksheet('Target Vs Achievement')

        identity_headers = [ROLE_LABELS[role] for role in roles]
        identity_headers.append('Sales Territories')
        identity_count = len(identity_headers)
        last_col = identity_count + len(buckets) * 4
        remarks_col = last_col

        sheet.set_column(0, identity_count - 1, 24)
        sheet.set_column(identity_count, last_col - 1, 16)
        sheet.set_column(remarks_col, remarks_col, 24)

        sheet.merge_range(
            0, 0, 0, last_col,
            'Sales Person Wise Target Vs Achievement with Variance-{0} ({1} Month)'.format(
                self.year, len(buckets)),
            title_fmt)

        applied = 'Zone Level: {0}   |   Period: {1} - {2}'.format(
            data['zone_level_label'], start_str, end_str)
        for label, value in data['applied_filters']:
            applied += '   |   {0}: {1}'.format(label, value)
        sheet.merge_range(1, 0, 1, last_col, applied, sub_fmt)

        for col, header in enumerate(identity_headers):
            sheet.merge_range(2, col, 4, col, header, header_fmt)

        for index, bucket in enumerate(buckets):
            first_col = identity_count + index * 4
            sheet.merge_range(2, first_col, 2, first_col + 3, bucket['label'], header_fmt)
            sheet.merge_range(3, first_col, 3, first_col + 3, bucket['short_label'], header_fmt)
            for offset, header in enumerate(
                    ('Target', 'Achievement', '%.Ach', 'Variance')):
                sheet.write(4, first_col + offset, header, header_fmt)
        sheet.merge_range(2, remarks_col, 4, remarks_col, 'Remarks', header_fmt)

        row = 5
        for entry in data['rows']:
            for col, role in enumerate(roles):
                sheet.write(row, col, entry['roles'].get(role) or '', text_fmt)
            sheet.write(row, identity_count - 1, entry['territory_names'], text_fmt)
            for index, cell in enumerate(entry['cells']):
                first_col = identity_count + index * 4
                sheet.write(row, first_col, round(cell['target'], 2), num_fmt)
                sheet.write(row, first_col + 1, round(cell['achievement'], 2), num_fmt)
                sheet.write(row, first_col + 2, round(cell['percentage'], 2), pct_fmt)
                sheet.write(row, first_col + 3, round(cell['variance'], 2), num_fmt)
            sheet.write(row, remarks_col, '', text_fmt)
            row += 1

        sheet.merge_range(row, 0, row, identity_count - 1, 'Grand Total', total_text_fmt)
        for index, cell in enumerate(data['grand_total']):
            first_col = identity_count + index * 4
            sheet.write(row, first_col, round(cell['target'], 2), total_num_fmt)
            sheet.write(row, first_col + 1, round(cell['achievement'], 2), total_num_fmt)
            sheet.write(row, first_col + 2, round(cell['percentage'], 2), total_pct_fmt)
            sheet.write(row, first_col + 3, round(cell['variance'], 2), total_num_fmt)
        sheet.write(row, remarks_col, '', total_text_fmt)

        sheet.freeze_panes(5, identity_count)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': 'Sales Person Wise Target Vs Achievement with Variance',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=sales.person.target.achievement.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
