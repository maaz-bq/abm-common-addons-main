from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_date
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


class MonthWiseProductionSalesReport(models.TransientModel):
    _name = "month.wise.production.sales.report.wizard"
    _description = "Month wise Production Sales Report"

    file_data = fields.Binary('Month wise Production Sales Report')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    product_id = fields.Many2one('product.product', string='Product',
                                 domain="[('state', '=', 'approve'),('product_group', '=', 'product')]")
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

    def month_wise_production_sales_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.month_wise_production_sales_report_sql(start_date, end_date, product_id, location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Month wise Production Sales Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Month wise Production Sales Report (%s - %s)' % (start_date, end_date))

        # sale report
        head_row = 2
        head_col = 0

        sheet.write(head_row, head_col, 'Brand Name', format1)
        head_col = head_col + 1
        for m in data['month_name_list']:
            sheet.write(head_row, head_col, m, format2)
            head_col = head_col + 1
        sheet.write(head_row, head_col, 'Total', format2)

        sheet.merge_range(0, 0, 0, head_col, "Sales Report", format0)
        sheet.merge_range(1, 0, 1, head_col, "F/Y- {0} - {1}".format(self.start_date.year, self.end_date.year), format2)

        row = head_row + 1
        col = 0
        total_qty = 0

        for i in data['sales_data_list']:
            sheet.write(row, col, i['product_name'], format4)
            col = col + 1

            month_qty_dict = i['month_qty_list'][0]

            for k in month_qty_dict:
                sheet.write(row, col, round(month_qty_dict[k]['total_out'], 2), format6)
                total_qty = total_qty + month_qty_dict[k]['total_out']
                col = col + 1
            sheet.write(row, col, round(total_qty, 2), format6)

            row = row + 1
            col = 0
            total_qty = 0

        final_row = row
        final_col = 1

        sale_total_qty_dict = data['sale_total_qty'][0]['month_qty_list'][0]

        for total in sale_total_qty_dict:
            sheet.write(final_row, final_col, round(sale_total_qty_dict[total]['total_out'], 2), format7)
            total_qty = total_qty + sale_total_qty_dict[total]['total_out']
            final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_qty, 2), format7)

        # production report
        head_row = final_row + 12
        head_col = 0

        sheet.write(head_row, head_col, 'Brand Name', format1)
        head_col = head_col + 1
        for m in data['month_name_list']:
            sheet.write(head_row, head_col, m, format2)
            head_col = head_col + 1
        sheet.write(head_row, head_col, 'Total', format2)

        sheet.merge_range(head_row-2, 0, head_row-2, head_col, "Production Report", format0)
        sheet.merge_range(head_row-1, 0, head_row-1, head_col, "F/Y- {0} - {1}".format(self.start_date.year, self.end_date.year), format2)

        row = head_row + 1
        col = 0
        total_qty = 0

        for i in data['production_data_list']:
            sheet.write(row, col, i['product_name'], format4)
            col = col + 1

            month_qty_dict = i['month_qty_list'][0]

            for k in month_qty_dict:
                sheet.write(row, col, round(month_qty_dict[k]['total_in'], 2), format6)
                total_qty = total_qty + month_qty_dict[k]['total_in']
                col = col + 1
            sheet.write(row, col, round(total_qty, 2), format6)

            row = row + 1
            col = 0
            total_qty = 0

        final_row = row
        final_col = 1

        production_total_qty_dict = data['production_total_qty'][0]['month_qty_list'][0]

        for total in production_total_qty_dict:
            sheet.write(final_row, final_col, round(production_total_qty_dict[total]['total_in'], 2), format7)
            total_qty = total_qty + production_total_qty_dict[total]['total_in']
            final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_qty, 2), format7)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Month wise Production Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=month.wise.production.sales.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    # def raw_materials_inventory_report_pdf(self):
    #     start_date = self.start_date
    #     end_date = self.end_date
    #     product_id = self.product_id
    #     location_id = self.location_id
    #
    #     # get data from sql
    #     data = self.raw_materials_inventory_report_sql(start_date, end_date, product_id, location_id)
    #
    #     return self.env.ref(
    #         'custom_manufacturing_reports.raw_material_inventory_report_tmpl').with_context(landscape=False).report_action(self, data=data)

    def month_wise_production_sales_report_sql(self, start_date, end_date, product_id, location_id):
        delta = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month) + 1

        if delta > 12:
            raise ValidationError('Unable to process due to date range is more than 12 months.')

        month_list = [(start_date + relativedelta(months=i)).month for i in range(delta)]

        month_name_list = [format_date(self.env, (start_date + relativedelta(months=i)), date_format="MMMM") for i in
                           range(delta)]

        month_qty_list = [{rec: {'total_in': 0.00, 'total_out': 0.00} for rec in month_list}]

        productFilter = ""
        if product_id:
            productFilter = "AND sm.product_id = %s" % product_id.id

        # sales report
        sales_data_sql = """
                    SELECT mon_tbl.mon, product_id, COALESCE(SUM(total_out), 0) AS total_out
                    FROM (
                        SELECT EXTRACT(MONTH FROM month) AS mon
                        FROM generate_series('{0}'::DATE, '{1}'::DATE, '1 months') month
                    ) mon_tbl
                    LEFT JOIN (
                        SELECT mon, product_id, total_out
                        FROM(
                            SELECT EXTRACT(MONTH FROM sm.date) AS mon, sm.product_id,
                            COALESCE(SUM(CASE
                                WHEN sm.location_id = {3} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS total_out
                            FROM stock_move sm
                            JOIN product_product pp ON pp.id = sm.product_id
                            JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            JOIN stock_location sl ON sl.id = sm.location_id
                            WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True AND sm.location_id = {3}
                            AND DATE(date) BETWEEN '{0}' AND '{1}' {2}
                            GROUP BY EXTRACT(MONTH FROM sm.date), sm.product_id
                            ORDER BY EXTRACT(MONTH FROM sm.date), sm.product_id
                        ) tbl1
                    ) mtbl ON mtbl.mon = mon_tbl.mon
                    GROUP BY mon_tbl.mon, mtbl.product_id
                    ORDER BY mon_tbl.mon, mtbl.product_id;
                    """.format(start_date, end_date, productFilter, location_id.id)
        self.env.cr.execute(sales_data_sql)
        sales_data_res = self.env.cr.dictfetchall()

        sales_data_list = []
        sale_total_qty = [{'month_qty_list': copy.deepcopy(month_qty_list)}]

        for rec in sales_data_res:
            if rec['product_id'] is not None:
                vals = {
                    'product_name': self.env['product.product'].browse(rec['product_id']).name,
                    'product_id': rec['product_id'],
                    'month_qty_list': copy.deepcopy(month_qty_list)
                }
                sales_data_list.append(vals)

        for i in sales_data_list:
            prod_id = i['product_id']
            month_qty_list = i['month_qty_list']
            month_qty_dict = month_qty_list[0]

            sale_total_qty_dict = sale_total_qty[0]['month_qty_list'][0]

            for j in sales_data_res:
                sql_prod_id = j['product_id']
                mon = j['mon']

                if prod_id == sql_prod_id:
                    for k in month_qty_dict:
                        if k == mon:
                            month_qty_dict[k]['total_out'] = j['total_out']
                            break
                    for l in sale_total_qty_dict:
                        if l == mon:
                            sale_total_qty_dict[l]['total_out'] += j['total_out']
                            break

        # production report
        production_data_sql = """
                            SELECT mon_tbl.mon, product_id, COALESCE(SUM(total_in), 0) AS total_in
                            FROM (
                                SELECT EXTRACT(MONTH FROM month) AS mon
                                FROM generate_series('{0}'::DATE, '{1}'::DATE, '1 months') month
                            ) mon_tbl
                            LEFT JOIN (
                                SELECT mon, product_id, total_in
                                FROM(
                                    SELECT EXTRACT(MONTH FROM sm.date) AS mon, sm.product_id,
                                    COALESCE(SUM(CASE
                                        WHEN sm.location_dest_id = {3} THEN COALESCE(product_uom_qty, 0) ELSE 0
                                    END), 0) AS total_in
                                    FROM stock_move sm
                                    JOIN product_product pp ON pp.id = sm.product_id
                                    JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                    JOIN stock_location sl ON sl.id = sm.location_id
                                    WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True AND sm.location_dest_id = {3}
                                    AND DATE(date) BETWEEN '{0}' AND '{1}' {2}
                                    GROUP BY EXTRACT(MONTH FROM sm.date), sm.product_id
                                    ORDER BY EXTRACT(MONTH FROM sm.date), sm.product_id
                                ) tbl1
                            ) mtbl ON mtbl.mon = mon_tbl.mon
                            GROUP BY mon_tbl.mon, mtbl.product_id
                            ORDER BY mon_tbl.mon, mtbl.product_id;
                            """.format(start_date, end_date, productFilter, location_id.id)
        self.env.cr.execute(production_data_sql)
        production_data_res = self.env.cr.dictfetchall()

        production_data_list = []
        production_total_qty = [{'month_qty_list': copy.deepcopy(month_qty_list)}]

        for rec in production_data_res:
            if rec['product_id'] is not None:
                vals = {
                    'product_name': self.env['product.product'].browse(rec['product_id']).name,
                    'product_id': rec['product_id'],
                    'month_qty_list': copy.deepcopy(month_qty_list)
                }
                production_data_list.append(vals)

        for i in production_data_list:
            prod_id = i['product_id']
            month_qty_list = i['month_qty_list']
            month_qty_dict = month_qty_list[0]
            production_total_qty_dict = production_total_qty[0]['month_qty_list'][0]

            for j in production_data_res:
                sql_prod_id = j['product_id']
                mon = j['mon']

                if prod_id == sql_prod_id:
                    for k in month_qty_dict:
                        if k == mon:
                            month_qty_dict[k]['total_in'] = j['total_in']
                            break
                    for l in production_total_qty_dict:
                        if l == mon:
                            production_total_qty_dict[l]['total_in'] += j['total_in']
                            break

        data = {
            'model': 'month.wise.production.sales.report.wizard',
            'form': self.read()[0],
            'sales_data_list': sales_data_list,
            'sale_total_qty': sale_total_qty,
            'production_data_list': production_data_list,
            'production_total_qty': production_total_qty,
            'month_name_list': month_name_list,
            'location_name': self.location_id.name,
        }

        return data
