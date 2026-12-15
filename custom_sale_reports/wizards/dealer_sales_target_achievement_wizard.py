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

REPORT_TITLE = 'Dealer Sales Target Vs Achivement'
REPORT_FILE_NAME = 'Dealer Sales Target Vs Achivement'

ZONE_LEVELS = [
    ('country', 'Country'),
    ('cluster', 'Cluster'),
    ('division', 'Sales Division'),
    ('region', 'Sales Region'),
    ('area', 'Sales Area'),
    ('territory', 'Sales Territory'),
]

ZONE_FIELD_MAP = {
    'country': ('country_id', 'res.country'),
    'cluster': ('sale_cluster_id', 'sale.cluster'),
    'division': ('sale_division_id', 'sale.division'),
    'region': ('sale_region_id', 'sale.region'),
    'area': ('sale_area_id', 'sale.area'),
    'territory': ('id', 'sale.territory'),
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


class DealerSalesTargetAchievementWizard(models.TransientModel):
    _name = 'dealer.sales.target.achievement.wizard'
    _description = REPORT_TITLE

    file_data = fields.Binary(string=REPORT_TITLE)

    zone_level = fields.Selection(
        ZONE_LEVELS, string='Zone Level', required=True, default='territory')

    country_ids = fields.Many2many(
        'res.country', 'dstaw_country_rel', 'wizard_id', 'country_id', string='Countries')
    cluster_ids = fields.Many2many(
        'sale.cluster', 'dstaw_cluster_rel', 'wizard_id', 'cluster_id', string='Clusters')
    division_ids = fields.Many2many(
        'sale.division', 'dstaw_division_rel', 'wizard_id', 'division_id',
        string='Sales Divisions')
    region_ids = fields.Many2many(
        'sale.region', 'dstaw_region_rel', 'wizard_id', 'region_id', string='Sales Regions')
    area_ids = fields.Many2many(
        'sale.area', 'dstaw_area_rel', 'wizard_id', 'area_id', string='Sales Areas')
    territory_ids = fields.Many2many(
        'sale.territory', 'dstaw_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Territories')

    year = fields.Integer(
        string='Year', required=True, default=lambda self: fields.Date.context_today(self).year)
    month_from = fields.Selection(
        MONTH_SELECTION, string='Start Month', required=True,
        default=lambda self: str(fields.Date.context_today(self).month))
    month_to = fields.Selection(
        MONTH_SELECTION, string='End Month', required=True,
        default=lambda self: str(fields.Date.context_today(self).month))

    date_from = fields.Date(
        string='Date From', compute='_compute_dates', readonly=True)
    date_to = fields.Date(
        string='Date To', compute='_compute_dates', readonly=True)

    employee_ids = fields.Many2many(
        'hr.employee', 'dstaw_employee_rel', 'wizard_id', 'employee_id',
        string='Sales Person',
        domain=[('has_sale_zone_assignment', '=', True)])
    sales_territory_ids = fields.Many2many(
        'sale.territory', 'dstaw_sales_territory_rel', 'wizard_id', 'territory_id',
        string='Sales Zones')

    @api.depends('year', 'month_from', 'month_to')
    def _compute_dates(self):
        for rec in self:
            rec.date_from = False
            rec.date_to = False
            if not (rec.year and rec.month_from and rec.month_to):
                continue
            month_from = int(rec.month_from)
            month_to = int(rec.month_to)
            if month_to < month_from:
                continue
            rec.date_from = date(rec.year, month_from, 1)
            rec.date_to = date(
                rec.year, month_to, calendar.monthrange(rec.year, month_to)[1])

    @api.constrains('year', 'month_from', 'month_to')
    def _check_dates(self):
        for rec in self:
            if rec.year and not (1900 <= rec.year <= 2999):
                raise ValidationError(_('Please enter a valid four digit Year.'))
            if rec.month_from and rec.month_to and int(rec.month_to) < int(rec.month_from):
                raise ValidationError(_('Start Month cannot be greater than End Month.'))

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
        zone_field_to_m2m = {
            'country': self.country_ids,
            'cluster': self.cluster_ids,
            'division': self.division_ids,
            'region': self.region_ids,
            'area': self.area_ids,
            'territory': self.territory_ids,
        }
        return zone_field_to_m2m[self.zone_level]

    @staticmethod
    def _role_employee_name(territory, zone_field, employee_field):
        zone_record = territory if zone_field is None else territory[zone_field]
        if not zone_record:
            return ''
        return zone_record[employee_field].name or ''

    def _joined_role_names(self, territories, zone_field, employee_field):
        names = []
        for territory in territories:
            name = self._role_employee_name(territory, zone_field, employee_field)
            if name and name not in names:
                names.append(name)
        return ', '.join(names)

    @staticmethod
    def _group_by_salesperson(territories):
        grouped = {}
        for territory in territories:
            employee = territory.so_employee_id
            entry = grouped.setdefault(
                employee.id or 0, {'employee': employee, 'territories': []})
            entry['territories'].append(territory)
        return [(entry['employee'], entry['territories']) for entry in grouped.values()]

    def _get_territories(self):
        """Sales territories included in the report after every filter."""
        self.ensure_one()
        Territory = self.env['sale.territory']
        selected = self._get_selected_zone_records()
        if selected:
            territories = Territory.search([(self._get_zone_field(), 'in', selected.ids)])
        else:
            territories = Territory.search([])

        if self.employee_ids:
            territories = territories.filtered(
                lambda t: t.so_employee_id in self.employee_ids)
        if self.sales_territory_ids:
            territories = territories.filtered(
                lambda t: t in self.sales_territory_ids)
        return territories

    def _get_target_map(self, territories):
        """{territory_id: target_amount} for headers overlapping the period."""
        self.ensure_one()
        if not territories:
            return {}
        domain = [
            ('target_type', '=', 'sales'),
            ('state', 'in', ('active', 'closed')),
            ('date_start', '<=', self.date_to),
            ('date_end', '>=', self.date_from),
            ('leaf_zone_id', 'in', territories.ids),
        ]
        groups = self.env['sales.zone.target.line'].sudo().read_group(
            domain, ['target_amount'], ['leaf_zone_id'])
        return {
            group['leaf_zone_id'][0]: group['target_amount'] or 0.0
            for group in groups if group['leaf_zone_id']
        }

    def _get_achievement_map(self, territories):
        """{territory_id: posted customer invoice total} for the period."""
        self.ensure_one()
        if not territories:
            return {}
        zone_ids = tuple(territories.ids) or (0,)
        params = {
            'date_start': self.date_from,
            'date_end': self.date_to,
            'zone_ids': zone_ids,
        }
        self.env.cr.execute(_ACHIEVEMENT_SQL, params)
        return {row['zone_id']: row['achievement'] or 0.0
                for row in self.env.cr.dictfetchall()}

    @staticmethod
    def _achievement_ratio(target, achievement):
        if not target:
            return 0.0
        return achievement / target

    def _build_report_data(self):
        self.ensure_one()
        territories = self._get_territories()
        target_map = self._get_target_map(territories)
        achievement_map = self._get_achievement_map(territories)

        rows = []
        for employee, group in self._group_by_salesperson(territories):
            target = sum(target_map.get(t.id, 0.0) for t in group)
            achievement = sum(achievement_map.get(t.id, 0.0) for t in group)
            variance = target - achievement
            rows.append({
                'sales_person': employee.name or '',
                'manager': self._joined_role_names(
                    group, 'sale_region_id', 'rsm_employee_id'),
                'asm': self._joined_role_names(
                    group, 'sale_area_id', 'asm_employee_id'),
                'target': target,
                'achievement': achievement,
                'achievement_ratio': self._achievement_ratio(target, achievement),
                'variance': variance,
            })

        rows.sort(key=lambda r: (
            (r['manager'] or '').lower(),
            (r['asm'] or '').lower(),
            (r['sales_person'] or '').lower(),
        ))

        grand_target = sum(row['target'] for row in rows)
        grand_achievement = sum(row['achievement'] for row in rows)
        grand_total = {
            'target': grand_target,
            'achievement': grand_achievement,
            'achievement_ratio': self._achievement_ratio(
                grand_target, grand_achievement),
            'variance': grand_target - grand_achievement,
        }

        return {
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
        if self.employee_ids:
            out.append((_('Sales Person'),
                        ', '.join(self.employee_ids.mapped('name'))))
        if self.sales_territory_ids:
            out.append((_('Sales Zones'),
                        ', '.join(self.sales_territory_ids.mapped('display_name'))))
        return out

    # ----- buttons -----------------------------------------------------------

    def download_excel(self):
        self.ensure_one()
        if not self.date_from or not self.date_to:
            raise ValidationError(_('Please select a valid Year and month range.'))

        data = self._build_report_data()
        start_str = self.date_from.strftime('%d-%b-%Y')
        end_str = self.date_to.strftime('%d-%b-%Y')
        file_name = '%s (%s - %s).xlsx' % (REPORT_FILE_NAME, start_str, end_str)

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
            'num_format': '0.00%'})
        pct_fmt.set_border()
        total_text_fmt = workbook.add_format({
            'font_size': 11, 'align': 'left', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699'})
        total_text_fmt.set_border()
        total_num_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '#,##0.00'})
        total_num_fmt.set_border()
        total_pct_fmt = workbook.add_format({
            'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'bold': True,
            'bg_color': '#FFE699', 'num_format': '0.00%'})
        total_pct_fmt.set_border()

        sheet = workbook.add_worksheet('Target Vs Achievement')
        headers = [
            'Sales Person Name', 'Manager', 'Asm', 'Target', 'Sales',
            '% Ach.', 'Variance',
        ]
        last_col = len(headers) - 1

        sheet.set_column(0, 2, 24)
        sheet.set_column(3, 6, 16)

        sheet.merge_range(
            0, 0, 0, last_col,
            'GDL %s - %s' % (REPORT_TITLE, self.year),
            title_fmt)

        applied = 'Period: {0} - {1}   |   Zone Level: {2}'.format(
            start_str, end_str, data['zone_level_label'])
        for label, value in data['applied_filters']:
            applied += '   |   {0}: {1}'.format(label, value)
        sheet.merge_range(1, 0, 1, last_col, applied, sub_fmt)

        for col, header in enumerate(headers):
            sheet.write(2, col, header, header_fmt)

        row = 3
        for entry in data['rows']:
            sheet.write(row, 0, entry['sales_person'], text_fmt)
            sheet.write(row, 1, entry['manager'], text_fmt)
            sheet.write(row, 2, entry['asm'], text_fmt)
            sheet.write(row, 3, round(entry['target'], 2), num_fmt)
            sheet.write(row, 4, round(entry['achievement'], 2), num_fmt)
            sheet.write(row, 5, entry['achievement_ratio'], pct_fmt)
            sheet.write(row, 6, round(entry['variance'], 2), num_fmt)
            row += 1

        gt = data['grand_total']
        sheet.write(row, 0, 'Grand Total', total_text_fmt)
        sheet.write(row, 1, '', total_text_fmt)
        sheet.write(row, 2, '', total_text_fmt)
        sheet.write(row, 3, round(gt['target'], 2), total_num_fmt)
        sheet.write(row, 4, round(gt['achievement'], 2), total_num_fmt)
        sheet.write(row, 5, gt['achievement_ratio'], total_pct_fmt)
        sheet.write(row, 6, round(gt['variance'], 2), total_num_fmt)

        sheet.freeze_panes(3, 3)

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': REPORT_TITLE,
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=dealer.sales.target.achievement.wizard'
                   '&field=file_data&id=%s&filename=%s' % (self.id, file_name),
            'target': 'self',
        }
