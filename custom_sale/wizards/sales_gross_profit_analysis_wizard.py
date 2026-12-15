from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class SaleGrossProfitAnalysisWizard(models.TransientModel):
    _name = "sale.gross.profit.analysis.wizard"
    _description = "Sale Gross Profit Analysis Wizard"

    excel_file_data = fields.Binary('Sale Gross Profit Analysis Report')
    start_date = fields.Date(string='From Date', required=True)
    end_date = fields.Date(string='To Date', required=True, default=fields.Date.context_today)

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def sales_gross_profit_analysis_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date

        # get data from sql
        data = self.sales_gross_profit_analysis_report_sql(start_date, end_date)

        return self.env.ref(
            'custom_sale.sales_gross_profit_analysis_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def sales_gross_profit_analysis_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date

        file_name = "Sales Gross Profit Analysis (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()
        # get data from sql
        data = self.sales_gross_profit_analysis_report_sql(start_date, end_date)
        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_text_wrap()
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('center')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format3.set_border()

        sheet = workbook.add_worksheet('Sales Gross Profit Analysis')

        start_date = data['start_date']
        end_date = data['end_date']

        sheet.merge_range(0, 0, 1, 13, 'Sales Gross Profit Analysis ({0} - {1})'.format(start_date, end_date), format0)
        sheet.write(2, 0, 'Date', format1)
        sheet.write(2, 1, 'Product', format1)
        sheet.write(2, 2, 'Sale Quantity', format1)
        sheet.write(2, 3, 'Return Quantity', format1)
        sheet.write(2, 4, 'Sold Quantity', format1)
        sheet.write(2, 5, 'Sales Price', format1)
        sheet.write(2, 6, 'Total Sales Value', format1)
        sheet.write(2, 7, 'Cost Price', format1)
        sheet.write(2, 8, 'Other Cost Price', format1)
        sheet.write(2, 9, 'Total Cost Price', format1)
        sheet.write(2, 10, 'Total Cost Value', format1)
        sheet.write(2, 11, 'Cost Price (Avg)', format1)
        sheet.write(2, 12, 'Unit Profit', format1)
        sheet.write(2, 13, 'Total Gross Profit', format1)

        t_sale_qty = 0
        t_ret_qty = 0
        t_sold_qty = 0
        t_sales_price = 0
        t_total_sale_value = 0
        t_cost_price = 0
        t_other_cost_price = 0
        t_cost_rate = 0
        t_total_cost = 0
        t_cost_avg = 0
        t_unit_gross = 0
        t_total_gross = 0

        row = 3
        col = 0
        for rec in data['csr']:
            sheet.write(row, col, rec['so_date'].replace('\'', ''), format2)
            sheet.write(row, col + 1, rec['product_name'], format2)
            sheet.write(row, col + 2, rec['sale_qty'], format2)
            t_sale_qty = t_sale_qty + rec['sale_qty']
            sheet.write(row, col + 3, rec['ret_qty'], format2)
            t_ret_qty = t_ret_qty + rec['ret_qty']
            sheet.write(row, col + 4, rec['sold_qty'], format2)
            t_sold_qty = t_sold_qty + rec['sold_qty']
            sheet.write(row, col + 5, rec['sales_price'], format2)
            t_sales_price = t_sales_price + rec['sales_price']
            sheet.write(row, col + 6, rec['total_sale_value'], format2)
            t_total_sale_value = t_total_sale_value + rec['total_sale_value']
            sheet.write(row, col + 7, rec['cost_price'], format2)
            t_cost_price = t_cost_price + rec['cost_price']
            sheet.write(row, col + 8, rec['other_cost_price'], format2)
            t_other_cost_price = t_other_cost_price + rec['other_cost_price']
            sheet.write(row, col + 9, rec['cost_rate'], format2)
            t_cost_rate = t_cost_rate + rec['cost_rate']
            sheet.write(row, col + 10, rec['total_cost'], format2)
            t_total_cost = t_total_cost + rec['total_cost']
            sheet.write(row, col + 11, rec['cost_avg'], format2)
            t_cost_avg = t_cost_avg + rec['cost_avg']
            sheet.write(row, col + 12, rec['unit_gross'], format2)
            t_unit_gross = t_unit_gross + rec['unit_gross']
            sheet.write(row, col + 13, rec['total_gross'], format2)
            t_total_gross = t_total_gross + rec['total_gross']
            row = row + 1

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, 0, final_row, 1, 'Total', format3)
        sheet.write(final_row, final_col + 2, t_sale_qty, format2)
        sheet.write(final_row, final_col + 3, t_ret_qty, format2)
        sheet.write(final_row, final_col + 4, t_sold_qty, format2)
        sheet.write(final_row, final_col + 6, t_sales_price, format2)
        sheet.write(final_row, final_col + 5, t_total_sale_value, format2)
        sheet.write(final_row, final_col + 7, t_cost_price, format2)
        sheet.write(final_row, final_col + 8, t_other_cost_price, format2)
        sheet.write(final_row, final_col + 9, t_cost_rate, format2)
        sheet.write(final_row, final_col + 10, t_total_cost, format2)
        sheet.write(final_row, final_col + 11, t_cost_avg, format2)
        sheet.write(final_row, final_col + 12, t_unit_gross, format2)
        sheet.write(final_row, final_col + 13, t_total_gross, format2)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'excel_file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Sale Gross Profit Analysis Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=sale.gross.profit.analysis.wizard&field=excel_file_data&id=%s&filename=%s' % (
            self.id, file_name),
            'target': 'self',
        }


    def sales_gross_profit_analysis_report_sql(self, start_date, end_date):
        start_date = datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        sale_qty = "SUM(CASE WHEN am.type = 'out_invoice' THEN COALESCE(aml.quantity, 0) ELSE 0 END)"
        ret_qty = "SUM(CASE WHEN am.type = 'out_refund' THEN COALESCE(aml.quantity, 0) ELSE 0 END)"
        sales_price = "aml.price_unit"
        cost_price = "COALESCE(sol.cost_price, 0)"
        other_cost_price = "COALESCE(sol.other_cost_price, 0)"
        cost_rate = "COALESCE(sol.cost_rate, 0)"
        data_sql = """
                    SELECT TO_CHAR(DATE(so.date_order), 'DD-Mon-YYYY') as so_date, aml.product_id,
                    {0} AS sale_qty, {1} AS ret_qty, {2} as sales_price,
                    {3} as cost_price, {4} as other_cost_price, {5} as cost_rate
                    FROM sale_order so
                    JOIN sale_order_line sol ON sol.order_id = so.id
                    JOIN sale_order_line_invoice_rel soli_rel ON soli_rel.order_line_id = sol.id
                    JOIN account_move_line aml ON aml.id = soli_rel.invoice_line_id
                    JOIN account_move am ON am.id = aml.move_id
                    WHERE am.type in ('out_invoice', 'out_refund') and invoice_payment_state='paid' and 
                    DATE(so.date_order) BETWEEN '{6}' and '{7}'
                    GROUP BY DATE(so.date_order), aml.product_id, aml.price_unit, 
                    sol.cost_price, sol.other_cost_price, sol.cost_rate
                    ORDER BY DATE(so.date_order), aml.product_id;
                    """.format(sale_qty, ret_qty, sales_price, cost_price, other_cost_price, cost_rate, start_date, end_date)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()
        data_list = []

        for d in data_res:
            if (d['sale_qty'] - d['ret_qty']) == 0:
                value = 1
            else:
                value = (d['sale_qty'] - d['ret_qty'])
            vals = {
                'so_date': d['so_date'],
                'product_name': self.env['product.product'].browse(d['product_id']).name,
                'sale_qty': d['sale_qty'],
                'ret_qty': d['ret_qty'],
                'sales_price': d['sales_price'],
                'cost_price': d['cost_price'],
                'other_cost_price': d['other_cost_price'],
                'cost_rate': d['cost_rate'],
                'sold_qty': (d['sale_qty'] - d['ret_qty']),
                'total_sale_value': (d['sale_qty'] - d['ret_qty']) * d['sales_price'],
                'total_cost': (d['sale_qty'] - d['ret_qty']) * d['cost_rate'],
                'cost_avg': ((d['sale_qty'] - d['ret_qty']) * d['cost_rate'])/value,
                'unit_gross': d['sales_price'] - ((d['sale_qty'] - d['ret_qty']) * d['cost_rate'])/value,
                'total_gross': (d['sales_price'] - ((d['sale_qty'] - d['ret_qty']) * d['cost_rate'])/value) * (d['sale_qty'] - d['ret_qty']),
            }
            data_list.append(vals)

        data = {
            'model': "sale.gross.profit.analysis.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'start_date': start_date,
            'end_date': end_date,
        }
        return data


# class SaleGrossProfitAnalysisReportXlsx(models.AbstractModel):
#     _name = 'report.custom_sale.sale_gross_profit_analysis_xlsx'
#     _inherit = 'report.report_xlsx.abstract'
#     _description = "Sale Gross Profit Analysis Report Xlsx"
#
#     def generate_xlsx_report(self, workbook, data, line):
#         format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
#         format0.set_align('center')
#         format0.set_border()
#         format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
#         format1.set_align('center')
#         format1.set_text_wrap()
#         format1.set_border()
#         format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
#         format2.set_align('center')
#         format2.set_border()
#         format3 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
#         format3.set_border()
#
#         sheet = workbook.add_worksheet('Sales Gross Profit Analysis')
#
#         start_date = data['start_date']
#         end_date = data['end_date']
#
#         sheet.merge_range(0, 0, 1, 13, 'Sales Gross Profit Analysis ({0} - {1})'.format(start_date, end_date), format0)
#         sheet.write(2, 0, 'Date', format1)
#         sheet.write(2, 1, 'Product', format1)
#         sheet.write(2, 2, 'Sale Quantity', format1)
#         sheet.write(2, 3, 'Return Quantity', format1)
#         sheet.write(2, 4, 'Sold Quantity', format1)
#         sheet.write(2, 5, 'Sales Price', format1)
#         sheet.write(2, 6, 'Total Sales Value', format1)
#         sheet.write(2, 7, 'Cost Price', format1)
#         sheet.write(2, 8, 'Other Cost Price', format1)
#         sheet.write(2, 9, 'Total Cost Price', format1)
#         sheet.write(2, 10, 'Total Cost Value', format1)
#         sheet.write(2, 11, 'Cost Price (Avg)', format1)
#         sheet.write(2, 12, 'Unit Profit', format1)
#         sheet.write(2, 13, 'Total Gross Profit', format1)
#
#         t_sale_qty = 0
#         t_ret_qty = 0
#         t_sold_qty = 0
#         t_sales_price = 0
#         t_total_sale_value = 0
#         t_cost_price = 0
#         t_other_cost_price = 0
#         t_cost_rate = 0
#         t_total_cost = 0
#         t_cost_avg = 0
#         t_unit_gross = 0
#         t_total_gross = 0
#
#         row = 3
#         col = 0
#         for rec in data['csr']:
#             sheet.write(row, col, rec['so_date'].replace('\'', ''), format2)
#             sheet.write(row, col+1, rec['product_name'], format2)
#             sheet.write(row, col+2, rec['sale_qty'], format2)
#             t_sale_qty = t_sale_qty + rec['sale_qty']
#             sheet.write(row, col+3, rec['ret_qty'], format2)
#             t_ret_qty = t_ret_qty + rec['ret_qty']
#             sheet.write(row, col+4, rec['sold_qty'], format2)
#             t_sold_qty = t_sold_qty + rec['sold_qty']
#             sheet.write(row, col+5, rec['sales_price'], format2)
#             t_sales_price = t_sales_price + rec['sales_price']
#             sheet.write(row, col+6, rec['total_sale_value'], format2)
#             t_total_sale_value = t_total_sale_value + rec['total_sale_value']
#             sheet.write(row, col+7, rec['cost_price'], format2)
#             t_cost_price = t_cost_price + rec['cost_price']
#             sheet.write(row, col+8, rec['other_cost_price'], format2)
#             t_other_cost_price = t_other_cost_price + rec['other_cost_price']
#             sheet.write(row, col+9, rec['cost_rate'], format2)
#             t_cost_rate = t_cost_rate + rec['cost_rate']
#             sheet.write(row, col+10, rec['total_cost'], format2)
#             t_total_cost = t_total_cost + rec['total_cost']
#             sheet.write(row, col+11, rec['cost_avg'], format2)
#             t_cost_avg = t_cost_avg + rec['cost_avg']
#             sheet.write(row, col+12, rec['unit_gross'], format2)
#             t_unit_gross = t_unit_gross + rec['unit_gross']
#             sheet.write(row, col+13, rec['total_gross'], format2)
#             t_total_gross = t_total_gross + rec['total_gross']
#             row = row + 1
#
#         final_row = row
#         final_col = 0
#         sheet.merge_range(final_row, 0, final_row, 1, 'Total', format3)
#         sheet.write(final_row, final_col + 2, t_sale_qty, format2)
#         sheet.write(final_row, final_col + 3, t_ret_qty, format2)
#         sheet.write(final_row, final_col + 4, t_sold_qty, format2)
#         sheet.write(final_row, final_col + 6, t_sales_price, format2)
#         sheet.write(final_row, final_col + 5, t_total_sale_value, format2)
#         sheet.write(final_row, final_col + 7, t_cost_price, format2)
#         sheet.write(final_row, final_col + 8, t_other_cost_price, format2)
#         sheet.write(final_row, final_col + 9, t_cost_rate, format2)
#         sheet.write(final_row, final_col + 10, t_total_cost, format2)
#         sheet.write(final_row, final_col + 11, t_cost_avg, format2)
#         sheet.write(final_row, final_col + 12, t_unit_gross, format2)
#         sheet.write(final_row, final_col + 13, t_total_gross, format2)
