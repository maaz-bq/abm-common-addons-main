from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
import calendar
from dateutil.relativedelta import relativedelta
import copy

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class MonthWiseProductionVarianceReportWizard(models.TransientModel):
    _name = "month.wise.production.variance.report.wizard"
    _description = "Production Variance Report"

    file_data = fields.Binary('Production Variance Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    location_id = fields.Many2one('stock.location', string='Location', required=True,
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")

    @api.onchange('date_range', 'financial_year')
    def onchange_date_range(self):
        if self.date_range:
            date = datetime.today()
            if self.date_range == 'today':
                self.start_date = date.strftime("%Y-%m-%d")
                self.end_date = date.strftime("%Y-%m-%d")
            if self.date_range == 'this_week':
                day_today = date - timedelta(days=date.weekday())
                self.start_date = (day_today - timedelta(days=date.weekday())).strftime("%Y-%m-%d")
                self.end_date = (day_today + timedelta(days=6)).strftime("%Y-%m-%d")
            if self.date_range == 'this_month':
                self.start_date = datetime(date.year, date.month, 1).strftime("%Y-%m-%d")
                self.end_date = datetime(date.year, date.month, calendar.mdays[date.month]).strftime("%Y-%m-%d")
            if self.date_range == 'this_quarter':
                if int((date.month - 1) / 3) == 0:  # First quarter
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 3, calendar.mdays[3]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 1:  # Second quarter
                    self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 6, calendar.mdays[6]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 2:  # Third quarter
                    self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 9, calendar.mdays[9]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 3:  # Fourth quarter
                    self.start_date = datetime(date.year, 10, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, calendar.mdays[12]).strftime("%Y-%m-%d")
            if self.date_range == 'this_financial_year':
                if self.financial_year == 'january_december':
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'april_march':
                    if date.month < 4:
                        self.start_date = datetime(date.year - 1, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 3, 31).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 3, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'july_june':
                    if date.month < 7:
                        self.start_date = datetime(date.year - 1, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 6, 30).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 6, 30).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(days=1))
            if self.date_range == 'yesterday':
                self.start_date = date.strftime("%Y-%m-%d")
                self.end_date = date.strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(days=7))
            if self.date_range == 'last_week':
                day_today = date - timedelta(days=date.weekday())
                self.start_date = (day_today - timedelta(days=date.weekday())).strftime("%Y-%m-%d")
                self.end_date = (day_today + timedelta(days=6)).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(months=1))
            if self.date_range == 'last_month':
                self.start_date = datetime(date.year, date.month, 1).strftime("%Y-%m-%d")
                self.end_date = datetime(date.year, date.month, calendar.mdays[date.month]).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(months=3))
            if self.date_range == 'last_quarter':
                if int((date.month - 1) / 3) == 0:  # First quarter
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 3, calendar.mdays[3]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 1:  # Second quarter
                    self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 6, calendar.mdays[6]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 2:  # Third quarter
                    self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 9, calendar.mdays[9]).strftime("%Y-%m-%d")
                if int((date.month - 1) / 3) == 3:  # Fourth quarter
                    self.start_date = datetime(date.year, 10, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, calendar.mdays[12]).strftime("%Y-%m-%d")
            date = (datetime.now() - relativedelta(years=1))
            if self.date_range == 'last_financial_year':
                if self.financial_year == 'january_december':
                    self.start_date = datetime(date.year, 1, 1).strftime("%Y-%m-%d")
                    self.end_date = datetime(date.year, 12, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'april_march':
                    if date.month < 4:
                        self.start_date = datetime(date.year - 1, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 3, 31).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 4, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 3, 31).strftime("%Y-%m-%d")
                if self.financial_year == 'july_june':
                    if date.month < 7:
                        self.start_date = datetime(date.year - 1, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year, 6, 30).strftime("%Y-%m-%d")
                    else:
                        self.start_date = datetime(date.year, 7, 1).strftime("%Y-%m-%d")
                        self.end_date = datetime(date.year + 1, 6, 30).strftime("%Y-%m-%d")

    @api.model
    def _get_default_date_range(self):
        return self.env.user.company_id.date_range

    @api.model
    def _get_default_financial_year(self):
        return self.env.user.company_id.financial_year

    financial_year = fields.Selection(
        [('april_march', '1 April to 31 March'),
         ('july_june', '1 july to 30 June'),
         ('january_december', '1 Jan to 31 Dec')],
        string='Financial Year', default=_get_default_financial_year)

    date_range = fields.Selection(
        [('today', 'Today'),
         ('this_week', 'This Week'),
         ('this_month', 'This Month'),
         ('this_quarter', 'This Quarter'),
         ('this_financial_year', 'This financial Year'),
         ('yesterday', 'Yesterday'),
         ('last_week', 'Last Week'),
         ('last_month', 'Last Month'),
         ('last_quarter', 'Last Quarter'),
         ('last_financial_year', 'Last Financial Year')],
        string='Date Range', default=_get_default_date_range
    )

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def month_wise_production_variance_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        location_id = self.location_id

        # get data from sql
        data = self.month_wise_production_variance_report_sql(start_date, end_date, location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Production Variance Report (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        # main header formatting
        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        # column header formatting
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('right')
        format3.set_border()

        # body formatting
        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('left')
        format4.set_border()
        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('center')
        format5.set_border()
        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format6.set_align('right')
        format6.set_border()

        # grand total formatting
        format7 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format7.set_border()
        format8 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format9.set_border()

        sheet = workbook.add_worksheet('Production Variance Report (%s - %s)' % (start_date, end_date))

        head_row = 3
        head_col = 0

        sheet.write(head_row, head_col, 'Sl. No.', format2)
        head_col = head_col + 1
        sheet.write(head_row, head_col, 'Date', format2)
        head_col = head_col + 1
        sheet.write(head_row, head_col, 'Description', format2)
        head_col = head_col + 1
        sheet.write(head_row, head_col, 'Issued RM (KG)', format2)
        head_col = head_col + 1
        sheet.merge_range(head_row, head_col, head_row, head_col + len(data['fg_product_list']) + 2, None, format2)

        head_row = 4
        head_col = 0
        sheet.merge_range(head_row, head_col, head_row + 1, head_col + 3, None, format2)
        head_col = head_col + 4
        for head in data['fg_product_list']:
            sheet.write(head_row, head_col, head['fg_product_name'], format2)
            sheet.write(head_row + 1, head_col, 'Used', format2)
            head_col = head_col + 1
        sheet.merge_range(head_row, head_col, head_row + 1, head_col, 'Total Used RM', format2)
        head_col = head_col + 1
        sheet.merge_range(head_row, head_col, head_row + 1, head_col, 'Total Wastage', format2)
        head_col = head_col + 1
        sheet.merge_range(head_row, head_col, head_row + 1, head_col, 'Total RM', format2)

        sheet.merge_range(0, 0, 0, head_col, 'Production Variance Report', format0)
        sheet.merge_range(1, 0, 1, head_col, "F/Y- {0} - {1}".format(start_date, end_date), format0)

        row = 6
        col = 0
        sl_no = 1
        total_used_rm = 0
        total_issued_rm = 0
        grand_total_used_rm = 0

        for line in data['csr']:
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['month'], format5)
            col = col + 1
            sheet.write(row, col, line['rm_product'], format4)
            col = col + 1
            sheet.write(row, col, round(line['issue_qty'], 2), format6)
            total_issued_rm = total_issued_rm + line['issue_qty']
            col = col + 1
            for line2 in line['fg_product_list']:
                sheet.write(row, col, round(line2['qty'], 2), format6)
                total_used_rm = total_used_rm + line2['qty']
                col = col + 1
            sheet.write(row, col, round(total_used_rm, 2), format6)
            col = col + 1
            sheet.write(row, col, round(line['issue_qty'] - total_used_rm, 2), format6)
            col = col + 1
            sheet.write(row, col, round(total_used_rm + (line['issue_qty'] - total_used_rm), 2), format6)

            row = row + 1
            col = 0
            sl_no = sl_no + 1
            total_used_rm = 0

        final_row = row
        final_col = 0

        sheet.merge_range(final_row, final_col, final_row, final_col + 2, 'Total', format7)
        final_col = final_col + 3
        sheet.write(final_row, final_col, total_issued_rm, format7)
        final_col = final_col + 1
        for t in data['total_fg_product_list']:
            sheet.write(final_row, final_col, round(t['qty'], 2), format7)
            grand_total_used_rm = grand_total_used_rm + t['qty']
            final_col = final_col + 1
        sheet.write(final_row, final_col, round(grand_total_used_rm, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_issued_rm - grand_total_used_rm, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(grand_total_used_rm + (total_issued_rm - grand_total_used_rm), 2), format7)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Production Variance Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=month.wise.production.variance.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def month_wise_production_variance_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.month_wise_production_variance_report_sql(start_date, end_date, product_id, location_id)

        return self.env.ref(
            'custom_manufacturing_reports.month_wise_production_variance_report_tmpl').with_context(landscape=False).report_action(
            self, data=data)

    def month_wise_production_variance_report_sql(self, start_date, end_date, location_id):
        data_sql = """
                    SELECT EXTRACT(MONTH FROM slmh.date) AS mon, slmrl.product_id, slmfl.product_id AS fg_product,
                    COALESCE(SUM(slmfl.qty * slmsrl.qty), 0) AS prod_qty
                    FROM single_line_mo2_head slmh
                    JOIN single_line_mo_fg_line slmfl ON slmfl.head_id = slmh.id
                    JOIN single_line_mo_rm_line slmrl ON slmrl.head_id = slmfl.head_id
                    JOIN single_line_mo2_std_head slmsh ON slmsh.id = slmfl.std_head_id
                    JOIN single_line_mo2_std_rm_line slmsrl ON (slmsrl.head_id = slmsh.id AND slmsrl.product_id = slmrl.product_id)
                    WHERE slmh.state = 'done' AND slmh.date BETWEEN '{0}' AND '{1}' AND slmh.location_id = {2}
                    GROUP BY EXTRACT(MONTH FROM slmh.date), TO_CHAR(slmh.date, 'Month'), slmrl.product_id, slmfl.product_id
                    ORDER BY EXTRACT(MONTH FROM slmh.date) asc, slmrl.product_id;
                    """.format(start_date, end_date, location_id.id)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        rm_data_sql = """
                    SELECT EXTRACT(MONTH FROM slmh.date) AS mon, TO_CHAR(slmh.date, 'Month') AS month_name, slmrl.product_id, COALESCE(SUM(slmrl.qty), 0) AS issue_qty
                    FROM single_line_mo2_head slmh
                    JOIN single_line_mo_rm_line slmrl ON slmrl.head_id = slmh.id
                    WHERE slmh.state = 'done' AND slmh.date BETWEEN '{0}' AND '{1}' AND slmh.location_id = {2}
                    GROUP BY EXTRACT(MONTH FROM slmh.date), TO_CHAR(slmh.date, 'Month'), slmrl.product_id
                    ORDER BY EXTRACT(MONTH FROM slmh.date) asc, slmrl.product_id;
                    """.format(start_date, end_date, location_id.id)
        self.env.cr.execute(rm_data_sql)
        rm_data_res = self.env.cr.dictfetchall()

        fg_product_list = []

        for rec in data_res:
            prod_name = self.env['product.product'].browse(rec['fg_product']).name
            vals = {
                'fg_product_id': rec['fg_product'],
                'fg_product_name': prod_name,
                'qty': 0.0
            }
            if vals not in fg_product_list:
                fg_product_list.append(vals)

        data_list = []
        for rec in rm_data_res:
            vals = {
                'mon': rec['mon'],
                'month': rec['month_name'],
                'rm_product_id': rec['product_id'],
                'rm_product': self.env['product.product'].browse(rec['product_id']).name,
                'issue_qty': rec['issue_qty'],
                'fg_product_list': copy.deepcopy(fg_product_list)
            }
            data_list.append(vals)

        total_fg_product_list = copy.deepcopy(fg_product_list)

        for i in data_list:
            rm_mon = i['mon']
            rm_product = i['rm_product_id']
            fg_product_list = i['fg_product_list']
            total_fg_product_list = total_fg_product_list

            for j in data_res:
                mon = j['mon']
                fg_product = j['fg_product']
                product_id = j['product_id']
                prod_qty = j['prod_qty']
                if rm_mon == mon and rm_product == product_id:
                    for k in fg_product_list:
                        if k['fg_product_id'] == fg_product:
                            k['qty'] = prod_qty
                            break
                    for l in total_fg_product_list:
                        if l['fg_product_id'] == fg_product:
                            l['qty'] += prod_qty
                            break

        data = {
            'model': 'month.wise.production.variance.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'fg_product_list': fg_product_list,
            'total_fg_product_list': total_fg_product_list,
            'location_name': self.location_id.name,
        }

        return data
