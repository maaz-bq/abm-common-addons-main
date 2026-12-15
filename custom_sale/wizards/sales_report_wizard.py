from odoo import fields, models, _, api
from odoo.exceptions import ValidationError
import datetime
from itertools import groupby

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class SalesReport(models.TransientModel):
    _name = "sales.report.wizard"
    _description = "Sales Report Wizard"

    file_data = fields.Binary('Sales Report')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    salesperson_id = fields.Many2one('res.users', string='Salesperson')
    crm_team_id = fields.Many2one('crm.team', string='Sales Team')
    currency_id = fields.Many2one('res.currency', string='Currency', readonly=True)
    report_type = fields.Selection([
        ('01', 'Product wise'),
        ('02', 'Invoice wise'),
        ('03', 'Customer & Date wise'),
        ('04', 'Category wise'),
        ('05', 'Category Summary wise'),
        ('06', 'Location wise'),
        ('07', 'Date wise'),
        ('08', 'Sales Return'),
    ], string='Report Type', required=True, default='01')
    partner_type = fields.Selection([
        ('retail', 'Retail Customer'),
        ('distributor', 'Distributor/Reseller'),
        ('corporate', 'Corporate Customer'),
        ('special', 'Special Discount'),
    ], string='Customer Type')
    partner_id = fields.Many2one('res.partner', string='Customer')
    location_id = fields.Many2one('stock.location', string='Location',
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")
    category_id = fields.Many2one('product.category', string='Product Category')
    product_id = fields.Many2one('product.product', string='Product', help="Main Product",
                                 domain="[('sale_ok', '=', True), ('state', '=', 'approve'), ('product_tmpl_id.categ_id', 'child_of', category_id)]")

    @api.onchange('partner_type')
    def _onchange_partner_type(self):
        partner_domain = [('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]
        if self.partner_type:
            partner_domain = partner_domain + [('mobile_customer_type', '=', self.partner_type)]
        return {'domain': {
            'partner_id': partner_domain,
        }}

    def date_constrains(self, start_date, end_date):
        if start_date:
            start_date = start_date
        else:
            start_date = datetime.datetime.strptime('2000-01-01', '%Y-%m-%d').date()

        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def sales_report_excel(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        partner_type = self.partner_type
        partner_id = self.partner_id.id
        category_id = self.category_id.id
        product_id = self.product_id.id
        salesperson_id = self.salesperson_id.id
        crm_team_id = self.crm_team_id.id
        location_id = self.location_id
        report_type = self.report_type

        if report_type == '06':
            # get data from sql
            data = self.location_wise_sales_report_sql(start_date, end_date, partner_type, partner_id, category_id,
                                                       product_id, salesperson_id, crm_team_id, location_id,
                                                       report_type)
        else:
            # get data from sql
            data = self.sales_report_sql(start_date, end_date, partner_type, partner_id, category_id, product_id,
                                         salesperson_id, crm_team_id, report_type)

        start_date = datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Sales Report (%s).xlsx" % (end_date)
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()

        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_border()

        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('right')
        format2.set_border()

        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('center')
        format3.set_border()

        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('left')
        format4.set_border()

        format5 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format5.set_align('right')
        format5.set_border()

        format6 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format6.set_align('center')
        format6.set_border()

        format7 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format7.set_align('right')
        format7.set_border()

        format8 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format8.set_align('left')
        format8.set_border()

        format9 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format9.set_align('center')
        format9.set_border()

        sheet = workbook.add_worksheet('Sales Report')

        report_type = data['form']['report_type']

        invoice_name = ""

        if report_type in ('01', '02'):

            sheet.merge_range(0, 0, 1, 11, 'Sales Report ({0})'.format(end_date), format0)

            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 6, 'Categories: {0}'.format(data['categ_name']), format1)
            else:
                sheet.merge_range(2, 0, 2, 6, 'Categories: All', format1)

            if data['partner_type']:
                sheet.merge_range(2, 7, 2, 11, 'Customer Type: {0}'.format(data['partner_type']), format1)
            else:
                sheet.merge_range(2, 7, 2, 11, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Customer', format1)
            sheet.write(3, 1, 'Date', format3)
            sheet.write(3, 2, 'Invoice', format3)
            sheet.write(3, 3, 'Sales Team', format3)
            sheet.write(3, 4, 'Salesperson', format3)
            sheet.write(3, 5, 'Description', format3)
            sheet.write(3, 6, 'Qty', format2)
            sheet.write(3, 7, 'Unit Price', format2)
            sheet.write(3, 8, 'Total Price', format2)
            sheet.write(3, 9, 'Debit', format2)
            sheet.write(3, 10, 'Credit', format2)
            sheet.write(3, 11, 'Balance', format2)

            total_debit = 0
            total_credit = 0
            total_balance = 0

            row = 4
            col = 0

            for rec in data['csr']:
                sheet.write(row, col, rec['customer_name'], format4)
                sheet.write(row, col + 1, "", format6)
                sheet.write(row, col + 2, "", format6)
                sheet.write(row, col + 3, "", format6)
                sheet.write(row, col + 4, "", format6)
                sheet.write(row, col + 5, "", format6)
                sheet.write(row, col + 6, "", format6)
                sheet.write(row, col + 7, "", format5)
                sheet.write(row, col + 8, "", format5)
                sheet.write(row, col + 9, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit = total_debit + rec['total_debit']
                sheet.write(row, col + 10, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit = total_credit + rec['total_credit']
                sheet.write(row, col + 11, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance = total_balance + rec['total_balance']
                row = row + 1
                for line in rec['line_list']:
                    if invoice_name != line['invoice_name']:
                        sheet.write(row, col, "", format4)
                        sheet.write(row, col + 1,
                                    datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime(
                                        '%d-%b-%Y'), format6)
                        sheet.write(row, col + 2, line['invoice_name'], format6)
                        sheet.write(row, col + 3, line['sales_team'], format6)
                        sheet.write(row, col + 4, line['salesperson_id'], format6)
                        sheet.write(row, col + 5, "", format6)
                        sheet.write(row, col + 6, "", format6)
                        sheet.write(row, col + 7, "", format5)
                        sheet.write(row, col + 8, "", format5)
                        sheet.write(row, col + 9, '{0:,.2f}'.format(line['debit']), format5)
                        sheet.write(row, col + 10, '{0:,.2f}'.format(line['credit']), format5)
                        sheet.write(row, col + 11, "", format5)
                        row = row + 1
                    if (invoice_name != line['invoice_name'] or invoice_name == line[
                        'invoice_name']) and report_type == '01':
                        sheet.write(row, col, "", format4)
                        sheet.write(row, col + 1, "", format6)
                        sheet.write(row, col + 2, "", format6)
                        sheet.write(row, col + 3, "", format6)
                        sheet.write(row, col + 4, "", format6)
                        sheet.write(row, col + 5, line['product_name'], format6)
                        if line['unit_id']:
                            sheet.write(row, col + 6, str(line['quantity']) + " " + str(line['unit_id']), format5)
                        else:
                            sheet.write(row, col + 6, str(line['quantity']), format6)
                        sheet.write(row, col + 7, '{0:,.2f}'.format(line['price_unit']), format5)
                        sheet.write(row, col + 8, '{0:,.2f}'.format(line['total_price']), format5)
                        sheet.write(row, col + 9, "", format5)
                        sheet.write(row, col + 10, "", format5)
                        sheet.write(row, col + 11, "", format5)
                        row = row + 1
                    invoice_name = line['invoice_name']

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 8, 'Total', format7)
            sheet.write(final_row, final_col + 9, '{0:,.2f}'.format(total_debit), format7)
            sheet.write(final_row, final_col + 10, '{0:,.2f}'.format(total_credit), format7)
            sheet.write(final_row, final_col + 11, '{0:,.2f}'.format(total_balance), format7)

            product_row = final_row + 5
            product_col = 0

            product_head_row = product_row + 2

            product_child_row = product_head_row + 1
            product_child_col = 0

            if report_type == '01':

                sheet.merge_range(product_row, product_col, product_row + 1, product_col + 6,
                                  'Product Sales Summary ({0})'.format(end_date), format0)

                sheet.write(product_head_row, 0, 'Product', format1)
                sheet.write(product_head_row, 1, 'Out Qty', format2)
                sheet.write(product_head_row, 2, 'Return Qty', format2)
                sheet.write(product_head_row, 3, 'Sold Qty', format2)
                sheet.write(product_head_row, 4, 'Out Amount', format2)
                sheet.write(product_head_row, 5, 'Return Amount', format2)
                sheet.write(product_head_row, 6, 'Sold Amount', format2)

                t_product_sold_qty = 0
                t_product_ret_qty = 0
                t_product_net_qty = 0
                t_product_sold_amt = 0
                t_product_ret_amt = 0
                t_product_net_amt = 0

                for product in data['product_list']:
                    sheet.write(product_child_row, product_child_col, product['product_name'], format4)
                    sheet.write(product_child_row, product_child_col + 1, '{0:,.3f}'.format(product['sold_qty']),
                                format5)
                    t_product_sold_qty = t_product_sold_qty + product['sold_qty']
                    sheet.write(product_child_row, product_child_col + 2, '{0:,.3f}'.format(product['ret_qty']),
                                format5)
                    t_product_ret_qty = t_product_ret_qty + product['ret_qty']
                    sheet.write(product_child_row, product_child_col + 3,
                                '{0:,.3f}'.format(product['sold_qty'] - product['ret_qty']), format5)
                    t_product_net_qty = t_product_net_qty + (product['sold_qty'] - product['ret_qty'])
                    sheet.write(product_child_row, product_child_col + 4, '{0:,.2f}'.format(product['sold_amt']),
                                format5)
                    t_product_sold_amt = t_product_sold_amt + product['sold_amt']
                    sheet.write(product_child_row, product_child_col + 5, '{0:,.2f}'.format(product['ret_amt']),
                                format5)
                    t_product_ret_amt = t_product_ret_amt + product['ret_amt']
                    sheet.write(product_child_row, product_child_col + 6, '{0:,.2f}'.format(product['net_amt']),
                                format5)
                    t_product_net_amt = t_product_net_amt + product['net_amt']
                    product_child_row = product_child_row + 1

                final_product_row = product_child_row
                final_product_col = 0

                sheet.write(final_product_row, final_product_col, 'Total', format7)
                sheet.write(final_product_row, final_product_col + 1, '{0:,.3f}'.format(t_product_sold_qty), format7)
                sheet.write(final_product_row, final_product_col + 2, '{0:,.3f}'.format(t_product_ret_qty), format7)
                sheet.write(final_product_row, final_product_col + 3, '{0:,.3f}'.format(t_product_net_qty), format7)
                sheet.write(final_product_row, final_product_col + 4, '{0:,.2f}'.format(t_product_sold_amt), format7)
                sheet.write(final_product_row, final_product_col + 5, '{0:,.2f}'.format(t_product_ret_amt), format7)
                sheet.write(final_product_row, final_product_col + 6, '{0:,.2f}'.format(t_product_net_amt), format7)

            sales_team_row = product_child_row + 5
            sales_team_col = 0

            sales_team_head_row = sales_team_row + 2

            sales_team_child_row = sales_team_head_row + 1
            sales_team_child_col = 0

            salesman_row = sales_team_child_row + 5
            salesman_col = 0

            salesman_head_row = salesman_row + 2

            salesman_child_row = salesman_head_row + 1
            salesman_child_col = 0

            sheet.merge_range(sales_team_row, sales_team_col, sales_team_row + 1, sales_team_col + 5,
                              'Sales Team Summary ({0})'.format(end_date), format0)

            sheet.write(sales_team_head_row, 0, 'Team Name', format1)
            sheet.write(sales_team_head_row, 1, 'Out Amount', format2)
            sheet.write(sales_team_head_row, 2, 'Return Amount', format2)
            sheet.write(sales_team_head_row, 3, 'Sold Amount', format2)
            sheet.write(sales_team_head_row, 4, 'Paid Amount', format2)
            sheet.write(sales_team_head_row, 5, 'Due Amount', format2)

            t_sales_team_sold_amt = 0
            t_sales_team_ret_amt = 0
            t_sales_team_net_amt = 0
            t_sales_team_paid_amt = 0
            t_sales_team_due_amt = 0

            for line in data['salesteam_list']:
                sheet.write(sales_team_child_row, sales_team_child_col, line['team_name'], format4)
                sheet.write(sales_team_child_row, sales_team_child_col + 1, '{0:,.2f}'.format(line['sold_amt']),
                            format5)
                t_sales_team_sold_amt = t_sales_team_sold_amt + line['sold_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 2, '{0:,.2f}'.format(line['ret_amt']),
                            format5)
                t_sales_team_ret_amt = t_sales_team_ret_amt + line['ret_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 3, '{0:,.2f}'.format(line['net_amt']),
                            format5)
                t_sales_team_net_amt = t_sales_team_net_amt + line['net_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 4, '{0:,.2f}'.format(line['paid_amt']),
                            format5)
                t_sales_team_paid_amt = t_sales_team_paid_amt + line['paid_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 5, '{0:,.2f}'.format(line['due_amt']),
                            format5)
                t_sales_team_due_amt = t_sales_team_due_amt + line['due_amt']
                sales_team_child_row = sales_team_child_row + 1

            final_sales_team_row = sales_team_child_row
            final_sales_team_col = 0

            sheet.write(final_sales_team_row, final_sales_team_col, 'Total', format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 1, '{0:,.2f}'.format(t_sales_team_sold_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 2, '{0:,.2f}'.format(t_sales_team_ret_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 3, '{0:,.2f}'.format(t_sales_team_net_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 4, '{0:,.2f}'.format(t_sales_team_paid_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 5, '{0:,.2f}'.format(t_sales_team_due_amt),
                        format7)

            sheet.merge_range(salesman_row, salesman_col, salesman_row + 1, salesman_col + 2,
                              'Salesperson Ranking Summary ({0})'.format(end_date), format0)

            sheet.write(salesman_head_row, 0, 'Salesperson', format1)
            sheet.write(salesman_head_row, 1, 'Total', format2)
            sheet.write(salesman_head_row, 2, 'Percentage', format2)

            t_salesman_total_amt = 0
            t_salesman_total_percent = 0

            for line in data['salesperson_data_list']:
                sheet.write(salesman_child_row, salesman_child_col, line['salesperson_name'], format4)
                sheet.write(salesman_child_row, salesman_child_col + 1, '{0:,.2f}'.format(line['net_sold_amt']),
                            format5)
                t_salesman_total_amt = t_salesman_total_amt + line['net_sold_amt']
                sheet.write(salesman_child_row, salesman_child_col + 2, '{0:,.2f} %'.format(line['achieve_perc']),
                            format5)
                t_salesman_total_percent = t_salesman_total_percent + line['achieve_perc']
                salesman_child_row = salesman_child_row + 1

            final_salesman_row = salesman_child_row
            final_salesman_col = 0

            sheet.write(final_salesman_row, final_salesman_col, 'Total', format7)
            sheet.write(final_salesman_row, final_salesman_col + 1, '{0:,.2f}'.format(t_salesman_total_amt),
                        format7)
            sheet.write(final_salesman_row, final_salesman_col + 2, '{0:,.2f}'.format(t_salesman_total_percent),
                        format7)

        if report_type == '07':
            sheet.merge_range(0, 0, 1, 7, 'Sales Report ({0})'.format(end_date), format0)

            if data['partner_type']:
                sheet.merge_range(2, 4, 2, 7, 'Customer Type: {0}'.format(data['partner_type']), format1)
            else:
                sheet.merge_range(2, 4, 2, 7, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Date', format3)
            sheet.write(3, 1, 'Customer', format1)
            sheet.write(3, 2, 'Invoice', format3)
            sheet.write(3, 3, 'Sales Team', format3)
            sheet.write(3, 4, 'Salesperson', format3)
            sheet.write(3, 5, 'Debit', format2)
            sheet.write(3, 6, 'Credit', format2)
            sheet.write(3, 7, 'Balance', format2)

            total_debit = 0
            total_credit = 0
            total_balance = 0

            row = 4
            col = 0

            for rec in data['csr']:
                sheet.write(row, col, datetime.datetime.strptime(str(rec['invoice_date']), '%Y-%m-%d').strftime(
                    '%d-%b-%Y'), format6)
                sheet.write(row, col + 1, "", format6)
                sheet.write(row, col + 2, "", format6)
                sheet.write(row, col + 3, "", format6)
                sheet.write(row, col + 4, "", format6)
                sheet.write(row, col + 5, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit = total_debit + rec['total_debit']
                sheet.write(row, col + 6, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit = total_credit + rec['total_credit']
                sheet.write(row, col + 7, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance = total_balance + rec['total_balance']
                row = row + 1
                for line in rec['line_list']:
                    if invoice_name != line['invoice_name']:
                        sheet.write(row, col, "", format4)
                        sheet.write(row, col + 1, line['customer_name'], format4)
                        sheet.write(row, col + 2, line['invoice_name'], format6)
                        sheet.write(row, col + 3, line['sales_team'], format6)
                        sheet.write(row, col + 4, line['salesperson_id'], format6)
                        sheet.write(row, col + 5, '{0:,.2f}'.format(line['debit']), format5)
                        sheet.write(row, col + 6, '{0:,.2f}'.format(line['credit']), format5)
                        sheet.write(row, col + 7, "", format5)
                        row = row + 1
                    invoice_name = line['invoice_name']

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 4, 'Total', format7)
            sheet.write(final_row, final_col + 5, '{0:,.2f}'.format(total_debit), format7)
            sheet.write(final_row, final_col + 6, '{0:,.2f}'.format(total_credit), format7)
            sheet.write(final_row, final_col + 7, '{0:,.2f}'.format(total_balance), format7)

            sales_team_row = final_row + 5
            sales_team_col = 0

            sales_team_head_row = sales_team_row + 2

            sales_team_child_row = sales_team_head_row + 1
            sales_team_child_col = 0

            salesman_row = sales_team_child_row + 5
            salesman_col = 0

            salesman_head_row = salesman_row + 2

            salesman_child_row = salesman_head_row + 1
            salesman_child_col = 0

            sheet.merge_range(sales_team_row, sales_team_col, sales_team_row + 1, sales_team_col + 5,
                              'Sales Team Summary ({0})'.format(end_date), format0)

            sheet.write(sales_team_head_row, 0, 'Team Name', format1)
            sheet.write(sales_team_head_row, 1, 'Out Amount', format2)
            sheet.write(sales_team_head_row, 2, 'Return Amount', format2)
            sheet.write(sales_team_head_row, 3, 'Sold Amount', format2)
            sheet.write(sales_team_head_row, 4, 'Paid Amount', format2)
            sheet.write(sales_team_head_row, 5, 'Due Amount', format2)

            t_sales_team_sold_amt = 0
            t_sales_team_ret_amt = 0
            t_sales_team_net_amt = 0
            t_sales_team_paid_amt = 0
            t_sales_team_due_amt = 0

            for line in data['salesteam_list']:
                sheet.write(sales_team_child_row, sales_team_child_col, line['team_name'], format4)
                sheet.write(sales_team_child_row, sales_team_child_col + 1, '{0:,.2f}'.format(line['sold_amt']),
                            format5)
                t_sales_team_sold_amt = t_sales_team_sold_amt + line['sold_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 2, '{0:,.2f}'.format(line['ret_amt']),
                            format5)
                t_sales_team_ret_amt = t_sales_team_ret_amt + line['ret_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 3, '{0:,.2f}'.format(line['net_amt']),
                            format5)
                t_sales_team_net_amt = t_sales_team_net_amt + line['net_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 4, '{0:,.2f}'.format(line['paid_amt']),
                            format5)
                t_sales_team_paid_amt = t_sales_team_paid_amt + line['paid_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 5, '{0:,.2f}'.format(line['due_amt']),
                            format5)
                t_sales_team_due_amt = t_sales_team_due_amt + line['due_amt']
                sales_team_child_row = sales_team_child_row + 1

            final_sales_team_row = sales_team_child_row
            final_sales_team_col = 0

            sheet.write(final_sales_team_row, final_sales_team_col, 'Total', format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 1, '{0:,.2f}'.format(t_sales_team_sold_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 2, '{0:,.2f}'.format(t_sales_team_ret_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 3, '{0:,.2f}'.format(t_sales_team_net_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 4, '{0:,.2f}'.format(t_sales_team_paid_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 5, '{0:,.2f}'.format(t_sales_team_due_amt),
                        format7)

            sheet.merge_range(salesman_row, salesman_col, salesman_row + 1, salesman_col + 2,
                              'Salesperson Ranking Summary ({0})'.format(end_date), format0)

            sheet.write(salesman_head_row, 0, 'Salesperson', format1)
            sheet.write(salesman_head_row, 1, 'Total', format2)
            sheet.write(salesman_head_row, 2, 'Percentage', format2)

            t_salesman_total_amt = 0
            t_salesman_total_percent = 0

            for line in data['salesperson_data_list']:
                sheet.write(salesman_child_row, salesman_child_col, line['salesperson_name'], format4)
                sheet.write(salesman_child_row, salesman_child_col + 1, '{0:,.2f}'.format(line['net_sold_amt']),
                            format5)
                t_salesman_total_amt = t_salesman_total_amt + line['net_sold_amt']
                sheet.write(salesman_child_row, salesman_child_col + 2, '{0:,.2f} %'.format(line['achieve_perc']),
                            format5)
                t_salesman_total_percent = t_salesman_total_percent + line['achieve_perc']
                salesman_child_row = salesman_child_row + 1

            final_salesman_row = salesman_child_row
            final_salesman_col = 0

            sheet.write(final_salesman_row, final_salesman_col, 'Total', format7)
            sheet.write(final_salesman_row, final_salesman_col + 1, '{0:,.2f}'.format(t_salesman_total_amt),
                        format7)
            sheet.write(final_salesman_row, final_salesman_col + 2, '{0:,.2f}'.format(t_salesman_total_percent),
                        format7)

        if report_type == "03":

            sheet.merge_range(0, 0, 1, 4, 'Sales Report ({0})'.format(end_date), format0)

            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 2, 'Categories: {0}'.format(data['categ_name']), format1)
                sheet.merge_range(2, 3, 2, 4, 'Customer Type: {0}'.format(partner_type), format1)
            else:
                sheet.merge_range(2, 0, 2, 2, 'Categories: All', format1)
                sheet.merge_range(2, 3, 2, 4, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Customer', format1)
            sheet.write(3, 1, 'Date', format3)
            sheet.write(3, 2, 'Debit', format2)
            sheet.write(3, 3, 'Credit', format2)
            sheet.write(3, 4, 'Balance', format2)

            total_debit_amt = 0
            total_credit_amt = 0
            total_balance_amt = 0

            row = 4
            col = 0

            for rec in data['customer_record_list']:
                sheet.write(row, col, rec['customer_name'], format4)
                sheet.write(row, col + 1, "", format6)
                sheet.write(row, col + 2, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit_amt = total_debit_amt + rec['total_debit']
                sheet.write(row, col + 3, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit_amt = total_credit_amt + rec['total_credit']
                sheet.write(row, col + 4, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance_amt = total_balance_amt + rec['total_balance']
                row = row + 1
                for line in rec['line_list']:
                    sheet.write(row, col, "", format4)
                    sheet.write(row, col + 1,
                                datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime(
                                    '%d-%b-%Y'), format6)
                    sheet.write(row, col + 2, '{0:,.2f}'.format(line['debit']), format5)
                    sheet.write(row, col + 3, '{0:,.2f}'.format(line['credit']), format5)
                    sheet.write(row, col + 4, "", format5)
                    row = row + 1

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format7)
            sheet.write(final_row, final_col + 2, '{0:,.2f}'.format(total_debit_amt), format7)
            sheet.write(final_row, final_col + 3, '{0:,.2f}'.format(total_credit_amt), format7)
            sheet.write(final_row, final_col + 4, '{0:,.2f}'.format(total_balance_amt), format7)

        if report_type == '04':

            if data['categ_name']:
                sheet.merge_range(0, 0, 1, 6,
                                  'Category wise Product Sales Summary ({0})'.format(end_date), format0)
                sheet.merge_range(2, 0, 2, 3, 'Categories: {0}'.format(data['categ_name']), format1)

                if data['partner_type']:
                    sheet.merge_range(2, 5, 2, 6, 'Customer Type: {0}'.format(partner_type), format1)
                else:
                    sheet.merge_range(2, 5, 2, 6, 'Customer Type: All', format1)

                sheet.write(3, 0, 'Product', format1)
                sheet.write(3, 1, 'Out Qty', format2)
                sheet.write(3, 2, 'Return Qty', format2)
                sheet.write(3, 3, 'Sold Qty', format2)
                sheet.write(3, 4, 'Out Amount', format2)
                sheet.write(3, 5, 'Return Amount', format2)
                sheet.write(3, 6, 'Sold Amount', format2)

            else:
                sheet.merge_range(0, 0, 1, 7,
                                  'Category wise Product Sales Summary ({0})'.format(end_date), format0)

                sheet.merge_range(2, 0, 2, 4, 'Categories: All', format1)

                if data['partner_type']:
                    sheet.merge_range(2, 5, 2, 7, 'Customer Type: {0}'.format(partner_type), format1)
                else:
                    sheet.merge_range(2, 5, 2, 7, 'Customer Type: All', format1)

                sheet.write(3, 0, 'Product Category', format1)
                sheet.write(3, 1, 'Product', format1)
                sheet.write(3, 2, 'Out Qty', format2)
                sheet.write(3, 3, 'Return Qty', format2)
                sheet.write(3, 4, 'Sold Qty', format2)
                sheet.write(3, 5, 'Out Amount', format2)
                sheet.write(3, 6, 'Return Amount', format2)
                sheet.write(3, 7, 'Sold Amount', format2)

            t_product_sold_qty = 0
            t_product_ret_qty = 0
            t_product_net_qty = 0
            t_product_sold_amt = 0
            t_product_ret_amt = 0
            t_product_net_amt = 0

            cat_wise_prod_row = 4
            cat_wise_prod_col = 0

            for product in data['product_list']:
                if data['categ_name']:
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col, product['product_name'], format4)
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 1, round(product['sold_qty'], 3), format5)
                    t_product_sold_qty = t_product_sold_qty + product['sold_qty']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 2, round(product['ret_qty'], 3), format5)
                    t_product_ret_qty = t_product_ret_qty + product['ret_qty']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 3,
                                round(product['sold_qty'] - product['ret_qty'], 3), format5)
                    t_product_net_qty = t_product_net_qty + (product['sold_qty'] - product['ret_qty'])
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 4, round(product['sold_amt'], 2), format5)
                    t_product_sold_amt = t_product_sold_amt + product['sold_amt']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 5, round(product['ret_amt'], 2), format5)
                    t_product_ret_amt = t_product_ret_amt + product['ret_amt']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 6, round(product['net_amt'], 2), format5)
                    t_product_net_amt = t_product_net_amt + product['net_amt']
                    cat_wise_prod_row = cat_wise_prod_row + 1
                else:
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col, product['category_name'], format4)
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 1, product['product_name'], format4)
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 2, round(product['sold_qty'], 3), format5)
                    t_product_sold_qty = t_product_sold_qty + product['sold_qty']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 3, round(product['ret_qty'], 3), format5)
                    t_product_ret_qty = t_product_ret_qty + product['ret_qty']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 4,
                                round(product['sold_qty'] - product['ret_qty'], 3), format5)
                    t_product_net_qty = t_product_net_qty + (product['sold_qty'] - product['ret_qty'])
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 5, round(product['sold_amt'], 2), format5)
                    t_product_sold_amt = t_product_sold_amt + product['sold_amt']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 6, round(product['ret_amt'], 2), format5)
                    t_product_ret_amt = t_product_ret_amt + product['ret_amt']
                    sheet.write(cat_wise_prod_row, cat_wise_prod_col + 7, round(product['net_amt'], 2), format5)
                    t_product_net_amt = t_product_net_amt + product['net_amt']
                    cat_wise_prod_row = cat_wise_prod_row + 1

            final_cat_wise_prod_row = cat_wise_prod_row
            final_cat_wise_prod_col = 0

            if data['categ_name']:
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col, 'Total', format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 1, round(t_product_sold_qty, 3), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 2, round(t_product_ret_qty, 3), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 3, round(t_product_net_qty, 3), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 4, round(t_product_sold_amt, 2), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 5, round(t_product_ret_amt, 2), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 6, round(t_product_net_amt, 2), format7)
            else:
                sheet.merge_range(final_cat_wise_prod_row, final_cat_wise_prod_col, final_cat_wise_prod_row,
                                  final_cat_wise_prod_col + 1, 'Total', format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 2, round(t_product_sold_qty, 3), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 3, round(t_product_ret_qty, 3), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 4, round(t_product_net_qty, 3), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 5, round(t_product_sold_amt, 2), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 6, round(t_product_ret_amt, 2), format7)
                sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 7, round(t_product_net_amt, 2), format7)

        if report_type == '05':

            sheet.merge_range(0, 0, 1, 6,
                              'Category wise Product Sales Summary ({0})'.format(end_date), format0)
            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 3, 'Categories: {0}'.format(data['categ_name']), format1)
            else:
                sheet.merge_range(2, 0, 2, 3, 'Categories: All', format1)

            if data['partner_type']:
                sheet.merge_range(2, 4, 2, 6, 'Customer Type: {0}'.format(partner_type), format1)
            else:
                sheet.merge_range(2, 4, 2, 6, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Product Category', format1)
            sheet.write(3, 1, 'Out Qty', format2)
            sheet.write(3, 2, 'Return Qty', format2)
            sheet.write(3, 3, 'Sold Qty', format2)
            sheet.write(3, 4, 'Out Amount', format2)
            sheet.write(3, 5, 'Return Amount', format2)
            sheet.write(3, 6, 'Sold Amount', format2)

            t_product_sold_qty = 0
            t_product_ret_qty = 0
            t_product_net_qty = 0
            t_product_sold_amt = 0
            t_product_ret_amt = 0
            t_product_net_amt = 0

            cat_wise_prod_row = 4
            cat_wise_prod_col = 0

            for line in data['categ_summary_list']:
                sheet.write(cat_wise_prod_row, cat_wise_prod_col, line['categ_name'], format4)
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 1, round(line['sold_qty'], 3), format5)
                t_product_sold_qty = t_product_sold_qty + line['sold_qty']
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 2, round(line['ret_qty'], 3), format5)
                t_product_ret_qty = t_product_ret_qty + line['ret_qty']
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 3,
                            round(line['sold_qty'] - line['ret_qty'], 3), format5)
                t_product_net_qty = t_product_net_qty + (line['sold_qty'] - line['ret_qty'])
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 4, round(line['sold_amt'], 2), format5)
                t_product_sold_amt = t_product_sold_amt + line['sold_amt']
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 5, round(line['ret_amt'], 2), format5)
                t_product_ret_amt = t_product_ret_amt + line['ret_amt']
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 6, round(line['net_amt'], 2), format5)
                t_product_net_amt = t_product_net_amt + line['net_amt']

                cat_wise_prod_row = cat_wise_prod_row + 1

            final_cat_wise_prod_row = cat_wise_prod_row
            final_cat_wise_prod_col = 0

            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col, 'Total', format7)
            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 1, round(t_product_sold_qty, 3), format7)
            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 2, round(t_product_ret_qty, 3), format7)
            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 3, round(t_product_net_qty, 3), format7)
            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 4, round(t_product_sold_amt, 2), format7)
            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 5, round(t_product_ret_amt, 2), format7)
            sheet.write(final_cat_wise_prod_row, final_cat_wise_prod_col + 6, round(t_product_net_amt, 2), format7)

        if report_type == '06':
            grand_sold_qty = 0
            grand_sold_amt = 0
            grand_ret_qty = 0
            grand_ret_amt = 0
            grand_net_qty = 0
            grand_net_amt = 0
            grand_paid_amt = 0
            grand_due_amt = 0

            row = 4
            col = 0

            for line in data['csr']:
                for line2 in line:
                    sheet.merge_range(0, 0, 1, 11, "Location wise Sales Report", format0)

                    sheet.merge_range(2, 0, 2, 5, 'Location: {0}'.format(data['location_name']),
                                      format1)
                    sheet.merge_range(2, 6, 2, 11, 'Customer Type: {0}'.format(data['partner_type']), format2)

                    sheet.write(3, 0, 'SN', format3)
                    sheet.write(3, 1, 'Customer', format1)
                    sheet.write(3, 2, 'Address', format1)
                    sheet.write(3, 3, 'Mobile', format1)
                    sheet.write(3, 4, 'Sales Qty.', format3)
                    sheet.write(3, 5, 'Sales Value', format2)
                    sheet.write(3, 6, 'Return Qty.', format3)
                    sheet.write(3, 7, 'Return Value', format2)
                    sheet.write(3, 8, 'Net Qty.', format3)
                    sheet.write(3, 9, 'Net Value', format2)
                    sheet.write(3, 10, 'Collection', format2)
                    sheet.write(3, 11, 'Due', format2)

                    sl_no = 1
                    total_sold_qty = 0
                    total_sold_amt = 0
                    total_ret_qty = 0
                    total_ret_amt = 0
                    total_net_qty = 0
                    total_net_amt = 0
                    total_paid_amt = 0
                    total_due_amt = 0

                    sheet.merge_range(row, col, row, col + 11, '{0}'.format(line[line2][0]['loc_name']), format1)

                    row = row + 1

                    for line3 in line[line2]:
                        sheet.write(row, col, sl_no, format6)
                        col = col + 1
                        sheet.write(row, col, line3['customer_name'], format4)
                        col = col + 1
                        sheet.write(row, col, line3['address'], format4)
                        col = col + 1
                        sheet.write(row, col, line3['mobile'], format4)
                        col = col + 1
                        sheet.write(row, col, line3['sold_qty'], format6)
                        total_sold_qty = total_sold_qty + line3['sold_qty']
                        grand_sold_qty = grand_sold_qty + line3['sold_qty']
                        col = col + 1
                        sheet.write(row, col, round(line3['sold_amt'], 2), format5)
                        total_sold_amt = total_sold_amt + line3['sold_amt']
                        grand_sold_amt = grand_sold_amt + line3['sold_amt']
                        col = col + 1
                        sheet.write(row, col, line3['ret_qty'], format6)
                        total_ret_qty = total_ret_qty + line3['ret_qty']
                        grand_ret_qty = grand_ret_qty + line3['ret_qty']
                        col = col + 1
                        sheet.write(row, col, round(line3['ret_amt'], 2), format5)
                        total_ret_amt = total_ret_amt + line3['ret_amt']
                        grand_ret_amt = grand_ret_amt + line3['ret_amt']
                        col = col + 1
                        sheet.write(row, col, line3['sold_qty'] - line3['ret_qty'], format6)
                        total_net_qty = total_net_qty + (line3['sold_qty'] - line3['ret_qty'])
                        grand_net_qty = grand_net_qty + (line3['sold_qty'] - line3['ret_qty'])
                        col = col + 1
                        sheet.write(row, col, round(line3['net_amt'], 2), format5)
                        total_net_amt = total_net_amt + line3['net_amt']
                        grand_net_amt = grand_net_amt + line3['net_amt']
                        col = col + 1
                        sheet.write(row, col, round(line3['paid_amt'], 2), format5)
                        total_paid_amt = total_paid_amt + line3['paid_amt']
                        grand_paid_amt = grand_paid_amt + line3['paid_amt']
                        col = col + 1
                        sheet.write(row, col, round(line3['due_amt'], 2), format5)
                        total_due_amt = total_due_amt + line3['due_amt']
                        grand_due_amt = grand_due_amt + line3['due_amt']

                        row = row + 1
                        col = 0
                        sl_no = sl_no + 1

                    total_row = row
                    total_col = 0

                    sheet.merge_range(total_row, total_col, total_row, total_col + 3, 'Total', format7)
                    total_col = total_col + 4
                    sheet.write(total_row, total_col, total_sold_qty, format9)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_sold_amt, format7)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_ret_qty, format9)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_ret_amt, format7)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_net_qty, format9)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_net_amt, format7)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_paid_amt, format7)
                    total_col = total_col + 1
                    sheet.write(total_row, total_col, total_due_amt, format7)

                    row = total_row + 1

            grand_row = row
            grand_col = 0

            sheet.merge_range(grand_row, grand_col, grand_row, grand_col + 3, 'Grand Total', format7)
            grand_col = grand_col + 4
            sheet.write(grand_row, grand_col, grand_sold_qty, format9)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_sold_amt, format7)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_ret_qty, format9)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_ret_amt, format7)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_net_qty, format9)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_net_amt, format7)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_paid_amt, format7)
            grand_col = grand_col + 1
            sheet.write(grand_row, grand_col, grand_due_amt, format7)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=sales.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def sales_report_pdf(self):
        # if self.start_date:
        #     start_date = self.start_date
        # else:
        #     start_date = datetime.datetime.strptime('2000-01-01', '%Y-%m-%d').date()
        #
        # if start_date > self.end_date:
        #     raise ValidationError(_('Start date cannot be greater than the end date.'))

        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        partner_type = self.partner_type
        partner_id = self.partner_id.id
        category_id = self.category_id.id
        product_id = self.product_id.id
        salesperson_id = self.salesperson_id.id
        crm_team_id = self.crm_team_id.id
        location_id = self.location_id
        report_type = self.report_type
        marketing_team_lead_id = self.marketing_team_lead_id.id
        sales_representative_id = self.sales_representative_id.id

        if report_type == '06':
            # get data from sql
            data = self.location_wise_sales_report_sql(start_date, end_date, partner_type, partner_id, category_id,
                                                       product_id, salesperson_id, crm_team_id, location_id,
                                                       report_type, marketing_team_lead_id, sales_representative_id)

            return self.env.ref(
                'custom_sale.location_wise_sales_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                          data=data)
        else:
            # get data from sql
            data = self.sales_report_sql(start_date, end_date, partner_type, partner_id, category_id, product_id,
                                         salesperson_id, crm_team_id, report_type, marketing_team_lead_id,
                                         sales_representative_id)

            return self.env.ref(
                'custom_sale.sales_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def sales_report_sql(self, start_date, end_date, partner_type, partner_id, category_id, product_id, salesperson_id,
                         crm_team_id, report_type):
        # start_date = datetime.datetime.strptime(str(start_date), '%d-%b-%Y').strftime('%d-%b-%Y')
        # end_date = datetime.datetime.strptime(str(end_date), '%d-%b-%Y').strftime('%d-%b-%Y')

        product_domain = [('sale_ok', '=', True), ('state', '=', 'approve')]

        if category_id and not product_id:
            product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id)]

        if category_id and product_id:
            product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id), ('id', '=', product_id)]

        product_ids = tuple(self.env['product.product'].search(product_domain).ids)

        categ_name = ''

        if category_id:
            categ_name = self.category_id.name

        startDateFilter = ""
        partnertypeFilter = ""
        partnerFilter = ""
        productFilter = ""
        salespersonFilter = ""
        salesTeamFilter = ""

        if start_date:
            startDateFilter = "%s" % start_date

        if partner_type:
            partnertypeFilter = "AND rp.mobile_customer_type = '{0}'".format(partner_type)

        if partner_id:
            partnerFilter = "AND amvl.partner_id = {0}".format(partner_id)

        if len(product_ids) > 1:
            productFilter = "AND amvl.product_id IN {0}".format(product_ids)
        else:
            if len(product_ids) > 1:
                productFilter = "AND amvl.product_id IN {0}".format(product_ids)
            elif len(product_ids) == 1:
                productFilter = "AND amvl.product_id = {0}".format(product_ids[0])
            else:
                raise ValidationError(_('No product(s) available.'))

        if salesperson_id:
            salespersonFilter = "AND amv.invoice_user_id = {0}".format(salesperson_id)
        if crm_team_id:
            salesTeamFilter = "AND amv.team_id = {0}".format(crm_team_id)

        if report_type != '07':
            data_head_sql = """
                            SELECT tbl1.partner_id, tbl1.customer_name, COALESCE(SUM(tbl1.total_debit), 0) AS total_debit, COALESCE(SUM(tbl2.total_credit), 0) AS total_credit
                            FROM(
                                SELECT amvl.partner_id as partner_id, rp.name AS customer_name,
                                    COALESCE(SUM(amv.amount_total_signed), 0) AS total_debit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                JOIN res_partner rp ON rp.id = amvl.partner_id
                                WHERE amv.state='posted'
                                AND amv.type in ('out_invoice', 'out_refund')
                                AND rp.customer_rank > 0
                                AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                                {2} {3} {4} {5}
                                GROUP BY amvl.partner_id, rp.name
                                ORDER BY rp.name
                            ) tbl1
                            LEFT JOIN (
                                SELECT amvl.partner_id, COALESCE(SUM(amvl.credit), 0) AS total_credit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                                GROUP BY amvl.partner_id
                            ) tbl2 ON tbl2.partner_id = tbl1.partner_id
                            GROUP BY tbl1.partner_id, tbl1.customer_name
                            ORDER BY tbl1.customer_name
                            """.format(startDateFilter, end_date, partnerFilter, salespersonFilter, salesTeamFilter,
                                       partnertypeFilter)
            self.env.cr.execute(data_head_sql)
            data_head_list = self.env.cr.dictfetchall()

            data_child_sql = """     
                        SELECT amvl.partner_id AS partner_id, rp.name AS customer_name, DATE(amv.invoice_date) AS invoice_date, 
                        amv.name AS invoice_name, amv.team_id AS sales_team, amv.invoice_user_id AS salesperson_id, amvl.product_id AS product_id, amvl.name AS product_name, COALESCE(amvl.quantity, 0) AS quantity, amvl.product_uom_id AS unit_id, 
                        amvl.price_unit AS price_unit, COALESCE((amvl.quantity * amvl.price_unit), 0) AS total_price,
                        COALESCE(SUM(amv.amount_total_signed), 0) AS debit,
                        COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS credit
                        FROM account_move amv
                        JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                        JOIN res_partner rp ON rp.id = amvl.partner_id
                        WHERE amv.state='posted'
                        AND amv.type in ('out_invoice', 'out_refund')
                        AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                        {2} {3} {4} {5} {6}
                        GROUP BY amvl.partner_id, rp.name, amv.team_id, amv.invoice_user_id, DATE(amv.invoice_date), amv.type, amvl.product_id, amv.name, amvl.name, amvl.quantity, amvl.product_uom_id, amvl.price_unit
                        ORDER BY rp.name, DATE(amv.invoice_date), amv.type
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter)
            self.env.cr.execute(data_child_sql)
            data_child_list = self.env.cr.dictfetchall()

            master_list = []

            for head_rec in data_head_list:
                line_list = []
                for child_rec in data_child_list:
                    if head_rec['partner_id'] == child_rec['partner_id']:
                        vals2 = {
                            'partner_id': child_rec['partner_id'],
                            'customer_name': child_rec['customer_name'],
                            'invoice_date': child_rec['invoice_date'],
                            'invoice_name': child_rec['invoice_name'],
                            'sales_team': self.env['crm.team'].browse(child_rec['sales_team']).name,
                            'salesperson_id': self.env['res.users'].browse(child_rec['salesperson_id']).name,
                            'product_name': child_rec['product_name'],
                            'quantity': child_rec['quantity'],
                            'unit_id': self.env['uom.uom'].browse(child_rec['unit_id']).name,
                            'price_unit': child_rec['price_unit'],
                            'total_price': child_rec['total_price'],
                            'debit': child_rec['debit'],
                            'credit': child_rec['credit']
                        }
                        line_list.append(vals2)
                # ---------
                vals = {
                    'partner_id': head_rec['partner_id'],
                    'customer_name': head_rec['customer_name'],
                    'total_debit': head_rec['total_debit'],
                    'total_credit': head_rec['total_credit'],
                    'total_balance': head_rec['total_debit'] - head_rec['total_credit'],
                    'line_list': line_list
                }
                master_list.append(vals)
        else:
            data_head_sql = """
                            SELECT tbl1.invoice_date, COALESCE(SUM(tbl1.total_debit), 0) AS total_debit, COALESCE(SUM(tbl2.total_credit), 0) AS total_credit
                            FROM(
                                SELECT DATE(amv.invoice_date) AS invoice_date,
                                    COALESCE(SUM(amv.amount_total_signed), 0) AS total_debit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                JOIN res_partner rp ON rp.id = amvl.partner_id
                                WHERE amv.state='posted'
                                AND amv.type in ('out_invoice', 'out_refund')
                                AND rp.customer_rank > 0
                                AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                             	{2} {3} {4} {5}
                                GROUP BY amv.invoice_date
                                ORDER BY amv.invoice_date
                            ) tbl1
                            LEFT JOIN (
                                SELECT DATE(amv.invoice_date) AS invoice_date, COALESCE(SUM(amvl.credit), 0) AS total_credit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                                GROUP BY amv.invoice_date
                            ) tbl2 ON tbl2.invoice_date = tbl1.invoice_date
                            GROUP BY tbl1.invoice_date
                            ORDER BY tbl1.invoice_date
                            """.format(startDateFilter, end_date, partnerFilter, salespersonFilter, salesTeamFilter,
                                       partnertypeFilter)
            self.env.cr.execute(data_head_sql)
            data_head_list = self.env.cr.dictfetchall()

            data_child_sql = """
                            SELECT amvl.partner_id AS partner_id, rp.name AS customer_name, DATE(amv.invoice_date) AS invoice_date, 
                                amv.name AS invoice_name, amv.team_id AS sales_team, amv.invoice_user_id AS salesperson_id,
                                COALESCE(SUM(amv.amount_total_signed), 0) AS debit,
                                COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS credit
                            FROM account_move amv
                            JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                            JOIN res_partner rp ON rp.id = amvl.partner_id
                            WHERE amv.state='posted'
                            AND amv.type in ('out_invoice', 'out_refund')
                            AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                            AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                            AND rp.customer_rank > 0
                            {2} {3} {4} {5} {6}
                            GROUP BY amvl.partner_id, rp.name, amv.team_id, amv.invoice_user_id, DATE(amv.invoice_date), amv.type, amv.name
                            ORDER BY rp.name, DATE(amv.invoice_date), amv.type
                            """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                       salesTeamFilter, partnertypeFilter)
            self.env.cr.execute(data_child_sql)
            data_child_list = self.env.cr.dictfetchall()

            master_list = []

            for head_rec in data_head_list:
                line_list = []
                for child_rec in data_child_list:
                    if head_rec['invoice_date'] == child_rec['invoice_date']:
                        vals2 = {
                            'partner_id': child_rec['partner_id'],
                            'customer_name': child_rec['customer_name'],
                            'invoice_date': child_rec['invoice_date'],
                            'invoice_name': child_rec['invoice_name'],
                            'sales_team': self.env['crm.team'].browse(child_rec['sales_team']).name,
                            'salesperson_id': self.env['res.users'].browse(child_rec['salesperson_id']).name,
                            'debit': child_rec['debit'],
                            'credit': child_rec['credit']
                        }
                        line_list.append(vals2)
                # ---------
                vals = {
                    'invoice_date': head_rec['invoice_date'],
                    'total_debit': head_rec['total_debit'],
                    'total_credit': head_rec['total_credit'],
                    'total_balance': head_rec['total_debit'] - head_rec['total_credit'],
                    'line_list': line_list
                }
                master_list.append(vals)

        product_list = []
        product_sql = """
                        SELECT
                            amvl.product_id AS product_id,
                            amvl.name AS product_name,
                            SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS sold_qty,
                            SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS ret_qty,
                            SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS sold_amt,
                            SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS ret_amt,
                            SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)) AS net_amt,
                            COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) as paid_amt,
                            COALESCE(SUM(amv.amount_residual_signed), 0) as due_amt
                        FROM account_move amv
                        JOIN account_move_line amvl ON amvl.move_id = amv.id
                        JOIN res_partner rp ON rp.id = amv.partner_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('out_invoice','out_refund')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                        {2} {3} {4} {5} {6}
                        GROUP BY amvl.name, amvl.product_id
                        ORDER BY amvl.name
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter)
        self.env.cr.execute(product_sql)
        product_dict = self.env.cr.dictfetchall()

        for prod in product_dict:
            prod_vals = {
                'category_name': self.env['product.product'].browse(prod['product_id']).categ_id.name,
                'product_name': prod['product_name'],
                'sold_qty': prod['sold_qty'],
                'ret_qty': prod['ret_qty'],
                'sold_amt': prod['sold_amt'],
                'ret_amt': prod['ret_amt'],
                'net_amt': prod['net_amt'],
                'paid_amt': prod['paid_amt'],
                'due_amt': prod['due_amt'],
            }
            product_list.append(prod_vals)

        salesperson_sql = """
                        SELECT amv.invoice_user_id AS salesperson_id,
                            COALESCE(SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)), 0) AS net_sold_amt
                        FROM account_move amv
                        JOIN account_move_line amvl ON amvl.move_id = amv.id
                        JOIN res_partner rp ON rp.id = amv.partner_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('out_invoice','out_refund')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                        {2} {3} {4} {5} {6}
                        GROUP BY amv.invoice_user_id
                        ORDER BY amv.invoice_user_id
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter)
        self.env.cr.execute(salesperson_sql)
        salesperson_list = self.env.cr.dictfetchall()

        salesperson_cum_amt_sql = """
                                SELECT COALESCE(SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)), 0) AS net_sold_amt
                                FROM account_move amv
                                JOIN account_move_line amvl ON amvl.move_id = amv.id
                                JOIN res_partner rp ON rp.id = amv.partner_id
                                WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                AND amv.state = 'posted'
                                AND amv.type in ('out_invoice','out_refund')
                                AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                                AND rp.customer_rank > 0
                                {2} {3} {4} {5} {6}
                               """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                          salesTeamFilter, partnertypeFilter)
        self.env.cr.execute(salesperson_cum_amt_sql)
        salesperson_cum_amt = self.env.cr.fetchone()[0]

        salesperson_data_list = []

        for rec in salesperson_list:
            try:
                achieve_perc = (rec['net_sold_amt'] / salesperson_cum_amt) * 100
            except:
                achieve_perc = 0
            vals = {
                'salesperson_name': self.env['res.users'].browse(rec['salesperson_id']).name,
                'net_sold_amt': rec['net_sold_amt'],
                'achieve_perc': achieve_perc,
            }
            salesperson_data_list.append(vals)

        salesteam_sql = """
                        SELECT
                            ctm.name AS team_name, 
                            SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS sold_amt,
                            SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS ret_amt,
                            SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)) AS net_amt,
                            COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS paid_amt,
                            COALESCE(SUM(amv.amount_residual_signed), 0) AS due_amt
                        FROM account_move AS amv
                        JOIN account_move_line amvl ON amvl.move_id = amv.id
                        JOIN crm_team AS ctm ON ctm.id = amv.team_id
                        JOIN res_partner rp ON rp.id = amv.partner_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('out_invoice','out_refund')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                        {2} {3} {4} {5} {6}
                        GROUP BY ctm.name
                        ORDER BY ctm.name
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter)
        self.env.cr.execute(salesteam_sql)
        salesteam_list = self.env.cr.dictfetchall()

        customer_record_list = []

        if report_type == '03':
            customer_data_sql = """
                                SELECT amvl.partner_id as partner_id, rp.name AS customer_name, DATE(amv.invoice_date) AS invoice_date, 
                                SUM(COALESCE(amv.amount_total_signed, 0)) AS debit,
                                SUM(COALESCE(amv.amount_total_signed - amv.amount_residual_signed, 0)) AS credit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                JOIN res_partner rp ON rp.id = amvl.partner_id
                                WHERE amv.state='posted'
                                AND amv.type in ('out_invoice', 'out_refund')
                                AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                                AND rp.customer_rank > 0
                                {2} {3}
                                GROUP BY amvl.partner_id, rp.name, DATE(amv.invoice_date), amv.type
                                ORDER BY rp.name, DATE(amv.invoice_date), amv.type
                                """.format(startDateFilter, end_date, partnerFilter, partnertypeFilter)
            self.env.cr.execute(customer_data_sql)
            customer_data_list = self.env.cr.dictfetchall()

            for head_rec in data_head_list:
                line_list = []
                for customer_rec in customer_data_list:
                    if head_rec['partner_id'] == customer_rec['partner_id']:
                        vals2 = {
                            'partner_id': customer_rec['partner_id'],
                            'customer_name': customer_rec['customer_name'],
                            'invoice_date': customer_rec['invoice_date'],
                            'debit': customer_rec['debit'],
                            'credit': customer_rec['credit']
                        }
                        line_list.append(vals2)
                # ---------
                vals = {
                    'partner_id': head_rec['partner_id'],
                    'customer_name': head_rec['customer_name'],
                    'total_debit': head_rec['total_debit'],
                    'total_credit': head_rec['total_credit'],
                    'total_balance': head_rec['total_debit'] - head_rec['total_credit'],
                    'line_list': line_list
                }
                customer_record_list.append(vals)

        categ_summary_list = []

        if report_type == '05':
            categ_summary_sql = """
                                SELECT pc.name AS categ_name, COALESCE(SUM(main_tbl.sold_qty), 0) AS sold_qty, COALESCE(SUM(main_tbl.ret_qty), 0) AS ret_qty,
                                COALESCE(SUM(main_tbl.sold_amt), 0) AS sold_amt, COALESCE(SUM(main_tbl.ret_amt), 0) AS ret_amt, COALESCE(SUM(main_tbl.net_amt), 0) AS net_amt,
                                COALESCE(SUM(main_tbl.paid_amt), 0) AS paid_amt, COALESCE(SUM(main_tbl.due_amt), 0) AS due_amt
                                FROM (
                                    SELECT
                                        amvl.product_id AS product_id,
                                        amvl.name AS product_name,
                                        SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS sold_qty,
                                        SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS ret_qty,
                                        SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS sold_amt,
                                        SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS ret_amt,
                                        SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)) AS net_amt,
                                        COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS paid_amt,
                                        COALESCE(SUM(amv.amount_residual_signed), 0) AS due_amt
                                    FROM account_move amv
                                    JOIN account_move_line amvl ON amvl.move_id = amv.id
                                    JOIN res_partner rp ON rp.id = amv.partner_id
                                    WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                    AND amv.state = 'posted'
                                    AND amv.type in ('out_invoice','out_refund')
                                    AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                                    AND rp.customer_rank > 0
                                    {2} {3} {4} {5} {6}
                                    GROUP BY amvl.name, amvl.product_id
                                    ORDER BY amvl.name
                                ) main_tbl
                                LEFT JOIN product_product pp ON pp.id = main_tbl.product_id
                                LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                LEFT JOIN product_category pc ON pc.id = pt.categ_id
                                GROUP BY pc.name
                                ORDER BY pc.name ASC
                                """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                           salesTeamFilter, partnertypeFilter)
            self.env.cr.execute(categ_summary_sql)
            categ_summary_list = self.env.cr.dictfetchall()

        data = {
            'model': 'sales.report.wizard',
            'form': self.read()[0],
            'csr': master_list,
            'product_list': product_list,
            'salesperson_list': salesperson_list,
            'salesperson_cum_amt': salesperson_cum_amt,
            'salesperson_data_list': salesperson_data_list,
            'salesteam_list': salesteam_list,
            'customer_record_list': customer_record_list,
            'categ_summary_list': categ_summary_list,
            'start_date': start_date,
            'end_date': end_date,
            'categ_name': categ_name,
            'partner_type': dict(self._fields['partner_type'].selection).get(self.partner_type)
        }

        return data

    def location_wise_sales_report_sql(self, start_date, end_date, partner_type, partner_id, category_id, product_id,
                                       salesperson_id, crm_team_id, location_id, report_type):
        # product_domain = [('sale_ok', '=', True), ('state', '=', 'approve')]
        #
        # if category_id and not product_id:
        #     product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id)]
        #
        # if category_id and product_id:
        #     product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id), ('id', '=', product_id)]
        #
        # product_ids = tuple(self.env['product.product'].search(product_domain).ids)
        #
        # categ_name = ''
        #
        # if category_id:
        #     categ_name = self.category_id.name

        startDateFilter = ""
        partnertypeFilter = ""
        partnerFilter = ""
        locationFilter = ""
        # productFilter = ""
        # salespersonFilter = ""
        # salesTeamFilter = ""

        location_name = "All"

        if start_date:
            startDateFilter = "%s" % start_date

        if partner_type:
            partnertypeFilter = "AND rp.mobile_customer_type = '{0}'".format(partner_type)

        if partner_id:
            partnerFilter = "AND rp.id = {0}".format(partner_id)

        if location_id:
            locationFilter = "AND amv.location_id = {0}".format(location_id.id)
            location_name = location_id.name

        # if len(product_ids) > 1:
        #     productFilter = "AND amvl.product_id IN {0}".format(product_ids)
        # else:
        #     if len(product_ids) > 1:
        #         productFilter = "AND amvl.product_id IN {0}".format(product_ids)
        #     elif len(product_ids) == 1:
        #         productFilter = "AND amvl.product_id = {0}".format(product_ids[0])
        #     else:
        #         raise ValidationError(_('No product(s) available.'))
        #
        # if salesperson_id:
        #     salespersonFilter = "AND amv.invoice_user_id = {0}".format(salesperson_id)
        # if crm_team_id:
        #     salesTeamFilter = "AND amv.team_id = {0}".format(crm_team_id)

        data_sql = """
                    SELECT COALESCE(sl.id, 100000) AS loc_id, sl.name AS loc_name, main_tbl.partner_id, main_tbl.customer_name, main_tbl.address, main_tbl.mobile,
                    COALESCE(SUM(main_tbl.sold_qty), 0) AS sold_qty, COALESCE(SUM(main_tbl.ret_qty), 0) AS ret_qty, COALESCE(SUM(main_tbl.sold_amt), 0) AS sold_amt,
                    COALESCE(SUM(main_tbl.ret_amt), 0) AS ret_amt, COALESCE(SUM(main_tbl.net_amt), 0) AS net_amt, COALESCE(SUM(main_tbl.paid_amt), 0) AS paid_amt,
                    COALESCE(SUM(main_tbl.due_amt), 0) AS due_amt
                    FROM (
                        SELECT tbl3.loc_id, tbl3.partner_id, tbl3.customer_name, tbl3.address, tbl3.mobile, COALESCE(SUM(tbl3.sold_qty), 0) AS sold_qty,
                            COALESCE(SUM(tbl3.ret_qty), 0) AS ret_qty, COALESCE(SUM(tbl3.sold_amt), 0) AS sold_amt, COALESCE(SUM(tbl3.ret_amt), 0) AS ret_amt,
                            COALESCE(SUM(tbl3.net_amt), 0) AS net_amt, COALESCE(SUM(tbl3.paid_amt), 0) AS paid_amt, COALESCE(SUM(tbl3.due_amt), 0) AS due_amt
                        FROM (
                            (SELECT amv.location_id AS loc_id, rp.id AS partner_id, rp.name AS customer_name, rp.street AS address, rp.mobile AS mobile,
                            SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS sold_qty,
                            SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS ret_qty,
                            SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS sold_amt,
                            SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS ret_amt,
                            SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)) AS net_amt,
                             0 AS paid_amt, 0 AS due_amt
                            FROM account_move amv
                            JOIN account_move_line amvl ON amvl.move_id = amv.id
                            JOIN res_partner rp ON rp.id = amv.partner_id
                            WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}' {2} {3} {4}
                            AND amv.state = 'posted'
                            AND amv.type in ('out_invoice','out_refund')
                            AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                            AND rp.customer_rank > 0
                            GROUP BY amv.location_id, rp.id, rp.name, rp.mobile, rp.street
                            ORDER BY rp.name)
                    
                            UNION ALL
                    
                            (SELECT amv.location_id AS loc_id, rp.id AS partner_id, rp.name AS customer_name, rp.street AS address, rp.mobile AS mobile,
                            0 AS sold_qty, 0 AS ret_qty, 0 AS sold_amt, 0 AS ret_amt, 0 AS net_amt, COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS paid_amt, COALESCE(SUM(amv.amount_residual_signed), 0) AS due_amt
                            FROM account_move amv
                            JOIN res_partner rp ON rp.id = amv.partner_id
                            WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}' {2} {3} {4}
                            AND amv.state = 'posted'
                            AND amv.type in ('out_invoice','out_refund')
                            AND rp.customer_rank > 0
                            GROUP BY amv.location_id, rp.id, rp.name, rp.mobile, rp.street
                            ORDER BY rp.name)
                        ) tbl3
                        GROUP BY tbl3.loc_id, tbl3.partner_id, tbl3.customer_name, tbl3.address, tbl3.mobile
                    ) main_tbl
                    LEFT JOIN stock_location sl ON sl.id = main_tbl.loc_id
                    GROUP BY sl.id, sl.name, main_tbl.partner_id, main_tbl.customer_name, main_tbl.address, main_tbl.mobile
                    ORDER BY sl.name, main_tbl.customer_name
                    """.format(startDateFilter, end_date, partnerFilter, partnertypeFilter, locationFilter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        # define a fuction for key
        def key_func(k):
            return k['loc_id']

        data_res = sorted(data_res, key=key_func)

        data_list = []

        for key, value in groupby(data_res, key_func):
            vals = {
                key: list(value)
            }
            data_list.append(vals)

        data = {
            'model': 'sales.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'start_date': start_date,
            'end_date': end_date,
            'partner_type': dict(self._fields['partner_type'].selection).get(
                self.partner_type) if self.partner_type else 'All',
            'location_name': location_name
        }

        return data
