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
    _inherit = "sales.report.wizard"
    _description = "Sales Report Wizard"

    marketing_team_lead_id = fields.Many2one('res.users', string="Marketing Team Lead")
    is_service_income = fields.Boolean(string='Include Service Income')
    is_contracting_income = fields.Boolean(string='Include Contracting Income')
    sales_representative_id = fields.Many2one('res.users', string='Sales Representative'
                                              )
    sale_payment_method = fields.Selection(
        selection=[
            ('cash', 'Cash'),
            ('credit', 'Credit'),
        ],
        string='Payment Method',
    )

    @api.onchange('marketing_team_lead_id')
    def get_sales_representative(self):
        for rec in self:
            if rec.marketing_team_lead_id:
                get_team = self.env['crm.team'].search([
                    ('user_id', '=', rec.marketing_team_lead_id.id)], limit=1)

                if get_team:
                    rec.team_id = get_team.id
                    sales_representatives = get_team.member_ids
                    return {'domain': {'sales_representative_id': [('id', 'in', sales_representatives.ids)]}}
                else:
                    return {'domain': {'sales_representative_id': []}}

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
        marketing_team_lead_id = self.marketing_team_lead_id.id
        sales_representative_id = self.sales_representative_id.id

        if report_type == '06':
            # get data from sql
            data = self.location_wise_sales_report_sql(start_date, end_date, partner_type, partner_id, category_id,
                                                       product_id, salesperson_id, crm_team_id, location_id,
                                                       report_type, marketing_team_lead_id, sales_representative_id)
        else:
            # get data from sql
            data = self.sales_report_sql(start_date, end_date, partner_type, partner_id, category_id, product_id,
                                         salesperson_id, crm_team_id, report_type, marketing_team_lead_id,
                                         sales_representative_id)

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

        if report_type in ('01', '02', '08'):

            sheet.merge_range(0, 0, 1, 20, 'Sales Report ({0})'.format(end_date), format0)

            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 10, 'Categories: {0}'.format(data['categ_name']), format1)
                sheet.merge_range(2, 12, 2, 20, 'Customer Type: {0}'.format(partner_type), format1)
            else:
                sheet.merge_range(2, 0, 2, 10, 'Categories: All', format1)
                sheet.merge_range(2, 12, 2, 20, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Partner Code', format1)
            sheet.write(3, 1, 'Customer', format1)
            sheet.write(3, 2, 'Customer Type', format1)
            sheet.write(3, 3, 'Date', format3)
            sheet.write(3, 4, 'Invoice', format3)
            sheet.write(3, 5, 'Marketing Team Lead', format3)
            sheet.write(3, 6, 'Sales Representative', format3)
            sheet.write(3, 7, 'Branch Location', format3)
            sheet.write(3, 8, 'Bill Person', format3)
            if report_type == '01' or '08':
                sheet.write(3, 9, 'Item Code', format1)
                sheet.write(3, 10, 'Description', format3)
                sheet.write(3, 11, 'Unit', format2)
                sheet.write(3, 12, 'Qty', format2)
                sheet.write(3, 13, 'Unit Price', format2)
                sheet.write(3, 14, 'Pricelist Discount (%)', format2)
                sheet.write(3, 15, 'Manual Discount (%)', format2)
                sheet.write(3, 16, 'Total Discount amount', format2)
                sheet.write(3, 17, 'Total Price after Deduct all Discount', format2)
                sheet.write(3, 18, 'Debit', format2)
                sheet.write(3, 19, 'Credit', format2)
                sheet.write(3, 20, 'Balance', format2)
            elif report_type == '02':
                sheet.write(3, 9, 'Debit', format2)
                sheet.write(3, 10, 'Credit', format2)
                sheet.write(3, 11, 'Balance', format2)
            total_debit = 0
            total_credit = 0
            total_balance = 0
            t_total_discount_amt = 0
            t_total_after_discount = 0

            row = 4
            col = 0

            for rec in data['csr']:
                if rec['line_list']:
                    sheet.write(row, col, rec['partner_code'], format4)
                    sheet.write(row, col + 1, rec['customer_name'], format4)
                    sheet.write(row, col + 2, rec['customer_type'], format4)
                    sheet.write(row, col + 3, "", format6)
                    sheet.write(row, col + 4, "", format6)
                    sheet.write(row, col + 5, "", format6)
                    sheet.write(row, col + 6, "", format5)
                    sheet.write(row, col + 7, "", format6)
                    sheet.write(row, col + 8, "", format6)
                    if report_type == '01' or '08':
                        sheet.write(row, col + 9, "", format4)
                        sheet.write(row, col + 10, "", format6)
                        sheet.write(row, col + 11, "", format5)
                        sheet.write(row, col + 12, "", format5)
                        sheet.write(row, col + 13, "", format5)
                        sheet.write(row, col + 14, "", format5)
                        sheet.write(row, col + 15, "", format5)
                        sheet.write(row, col + 16, "", format5)
                        sheet.write(row, col + 17, "", format5)
                        sheet.write(row, col + 18, '{0:,.2f}'.format(rec['total_debit']), format5)
                        total_debit = total_debit + rec['total_debit']
                        sheet.write(row, col + 19, '{0:,.2f}'.format(rec['total_credit']), format5)
                        total_credit = total_credit + rec['total_credit']
                        sheet.write(row, col + 20, '{0:,.2f}'.format(rec['total_balance']), format5)
                        total_balance = total_balance + rec['total_balance']
                    elif report_type == '02':
                        sheet.write(row, col + 9, '{0:,.2f}'.format(rec['total_debit']), format5)
                        total_debit = total_debit + rec['total_debit']
                        sheet.write(row, col + 10, '{0:,.2f}'.format(rec['total_credit']), format5)
                        total_credit = total_credit + rec['total_credit']
                        sheet.write(row, col + 11, '{0:,.2f}'.format(rec['total_balance']), format5)
                        total_balance = total_balance + rec['total_balance']

                    row = row + 1
                    for line in rec['line_list']:
                        if invoice_name != line['invoice_name']:
                            sheet.write(row, col, rec['partner_code'], format4)
                            sheet.write(row, col + 1, rec['customer_name'], format4)
                            sheet.write(row, col + 2, rec['customer_type'], format4)
                            sheet.write(row, col + 3,
                                        datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime(
                                            '%d-%b-%Y'), format6)
                            sheet.write(row, col + 4, line['invoice_name'], format6)
                            sheet.write(row, col + 5, line['marketing_team_lead'], format6)
                            sheet.write(row, col + 6, line['sales_representative'], format6)
                            sheet.write(row, col + 7, line['sales_team'], format6)
                            sheet.write(row, col + 8, line['salesperson_id'], format6)
                            if report_type == '01' or '08':
                                sheet.write(row, col + 9, "", format6)
                                sheet.write(row, col + 10, "", format6)
                                sheet.write(row, col + 11, "", format6)
                                sheet.write(row, col + 12, "", format6)
                                sheet.write(row, col + 13, "", format5)
                                sheet.write(row, col + 14, "", format5)
                                sheet.write(row, col + 15, "", format5)
                                sheet.write(row, col + 16, "", format5)
                                sheet.write(row, col + 17, "", format5)

                                sheet.write(row, col + 18, '{0:,.2f}'.format(line['debit']), format5)
                                sheet.write(row, col + 19, '{0:,.2f}'.format(line['credit']), format5)
                                sheet.write(row, col + 20, "", format5)
                            elif report_type == '02':
                                sheet.write(row, col + 9, '{0:,.2f}'.format(line['debit']), format5)
                                sheet.write(row, col + 10, '{0:,.2f}'.format(line['credit']), format5)
                                sheet.write(row, col + 11, "", format5)
                            # row = row + 1
                        if (invoice_name != line['invoice_name'] or invoice_name == line[
                            'invoice_name']) and report_type == '01' or '08':
                            sheet.write(row, col, rec['partner_code'], format4)
                            sheet.write(row, col + 1, rec['customer_name'], format4)
                            sheet.write(row, col + 2, rec['customer_type'], format4)
                            sheet.write(row, col + 3,
                                        datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime(
                                            '%d-%b-%Y'), format6)
                            sheet.write(row, col + 4, line['invoice_name'], format6)
                            sheet.write(row, col + 5, line['marketing_team_lead'], format6)
                            sheet.write(row, col + 6, line['sales_representative'], format6)
                            sheet.write(row, col + 7, line['sales_team'], format6)
                            sheet.write(row, col + 8, line['salesperson_id'], format6)
                            sheet.write(row, col + 9, line['product_code'], format6)
                            sheet.write(row, col + 10, line['product_name'], format6)

                            sheet.write(row, col + 11, str(line['unit_id']), format5)
                            if line['is_refund']:
                                sheet.write(row, col + 12, str(-line['quantity']), format6)
                            else:
                                sheet.write(row, col + 12, str(line['quantity']), format6)

                            sheet.write(row, col + 13, '{0:,.2f}'.format(line['price_unit']), format5)
                            sheet.write(row, col + 14, '{0:,.2f}'.format(line['pricelist_discount']), format5)
                            sheet.write(row, col + 15, '{0:,.2f}'.format(line['manual_discount']), format5)
                            if line['is_refund']:
                                sheet.write(row, col + 16, '{0:,.2f}'.format(-line['total_discount_amount']), format5)
                                sheet.write(row, col + 17, '{0:,.2f}'.format(-line['total_price_after_discount']),
                                            format5)
                                t_total_discount_amt = t_total_discount_amt - line['total_discount_amount']
                                t_total_after_discount = t_total_after_discount - line['total_price_after_discount']
                            else:
                                sheet.write(row, col + 16, '{0:,.2f}'.format(line['total_discount_amount']), format5)
                                sheet.write(row, col + 17, '{0:,.2f}'.format(line['total_price_after_discount']),
                                            format5)
                                t_total_discount_amt = t_total_discount_amt + line['total_discount_amount']
                                t_total_after_discount = t_total_after_discount + line['total_price_after_discount']

                            row = row + 1
                        invoice_name = line['invoice_name']

            final_row = row
            final_col = 0
            t_product_net_qty = 0
            t_product_net_amt = 0
            for product in data['product_list']:
                t_product_net_qty = t_product_net_qty + (product['sold_qty'] - product['ret_qty'])
                t_product_net_amt = t_product_net_amt + product['net_amt']
            if report_type == '01' or '08':
                sheet.merge_range(final_row, final_col, final_row, final_col + 11, 'Total', format7)
                sheet.write(final_row, final_col + 12, '{0:,.2f}'.format(t_product_net_qty), format7)
                sheet.write(final_row, final_col + 16, '{0:,.2f}'.format(t_total_discount_amt), format7)
                sheet.write(final_row, final_col + 17, '{0:,.2f}'.format(t_total_after_discount), format7)
                sheet.write(final_row, final_col + 18, '{0:,.2f}'.format(total_debit), format7)
                sheet.write(final_row, final_col + 19, '{0:,.2f}'.format(total_credit), format7)
                sheet.write(final_row, final_col + 20, '{0:,.2f}'.format(total_balance), format7)
            elif report_type == '02':
                sheet.merge_range(final_row, final_col, final_row, final_col + 8, 'Total', format7)
                sheet.write(final_row, final_col + 9, '{0:,.2f}'.format(total_debit), format7)
                sheet.write(final_row, final_col + 10, '{0:,.2f}'.format(total_credit), format7)
                sheet.write(final_row, final_col + 11, '{0:,.2f}'.format(total_balance), format7)
            product_row = final_row + 5
            product_col = 0

            product_head_row = product_row + 2

            product_child_row = product_head_row + 1
            product_child_col = 0

            if report_type == '01' or '08':

                sheet.merge_range(product_row, product_col, product_row + 1, product_col + 7,
                                  'Product Sales Summary ({0})'.format(end_date), format0)

                sheet.write(product_head_row, 0, 'Product', format1)
                sheet.write(product_head_row, 1, 'Out Qty', format2)
                sheet.write(product_head_row, 2, 'Return Qty', format2)
                sheet.write(product_head_row, 3, 'Sold Qty', format2)
                sheet.write(product_head_row, 4, 'Out Amount', format2)
                sheet.write(product_head_row, 5, 'Return Amount', format2)
                sheet.write(product_head_row, 6, 'Sold Amount', format2)
                sheet.write(product_head_row, 7,
                            'Sales Discount', format2)

                t_product_sold_qty = 0
                t_product_ret_qty = 0
                t_product_net_qty = 0
                t_product_sold_amt = 0
                t_product_ret_amt = 0
                t_product_net_amt = 0
                t_product_sales_discount = 0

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
                    sheet.write(product_child_row, product_child_col + 7,
                                '{0:,.2f}'.format(product.get('sales_discount', 0)), format5)
                    t_product_sales_discount = (
                        t_product_sales_discount + product.get('sales_discount', 0)
                    )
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
                sheet.write(final_product_row, final_product_col + 7,
                            '{0:,.2f}'.format(t_product_sales_discount), format7)

            sales_team_row = product_child_row + 5
            sales_team_col = 0

            sales_team_head_row = sales_team_row + 2

            sales_team_child_row = sales_team_head_row + 1
            sales_team_child_col = 0

            salesman_row = sales_team_child_row + 10
            salesman_col = 0

            salesman_head_row = salesman_row + 2

            salesman_child_row = salesman_head_row + 1
            salesman_child_col = 0

            if report_type in ('01', '02', '08'):
                sheet.merge_range(sales_team_row, sales_team_col, sales_team_row + 1, sales_team_col + 6,
                                  'Sales Team Summary ({0})'.format(end_date), format0)

                sheet.write(sales_team_head_row, 0, 'Branch Location', format1)
                sheet.write(sales_team_head_row, 1, 'Out Amount', format2)
                sheet.write(sales_team_head_row, 2, 'Return Amount', format2)
                sheet.write(sales_team_head_row, 3,
                            'Sales Discount', format2)
                sheet.write(sales_team_head_row, 4, 'Sold Amount', format2)
                sheet.write(sales_team_head_row, 5, 'Paid Amount', format2)
                sheet.write(sales_team_head_row, 6, 'Due Amount', format2)

                t_sales_team_sold_amt = 0
                t_sales_team_ret_amt = 0
                t_sales_team_sales_discount = 0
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
                    sheet.write(sales_team_child_row, sales_team_child_col + 3,
                                '{0:,.2f}'.format(line.get('sales_discount', 0)), format5)
                    t_sales_team_sales_discount = (
                        t_sales_team_sales_discount + line.get('sales_discount', 0)
                    )
                    sheet.write(sales_team_child_row, sales_team_child_col + 4, '{0:,.2f}'.format(line['net_amt']),
                                format5)
                    t_sales_team_net_amt = t_sales_team_net_amt + line['net_amt']
                    sheet.write(sales_team_child_row, sales_team_child_col + 5, '{0:,.2f}'.format(line['paid_amt']),
                                format5)
                    t_sales_team_paid_amt = t_sales_team_paid_amt + line['paid_amt']
                    sheet.write(sales_team_child_row, sales_team_child_col + 6, '{0:,.2f}'.format(line['due_amt']),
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
                sheet.write(final_sales_team_row, final_sales_team_col + 3,
                            '{0:,.2f}'.format(t_sales_team_sales_discount), format7)
                sheet.write(final_sales_team_row, final_sales_team_col + 4, '{0:,.2f}'.format(t_sales_team_net_amt),
                            format7)
                sheet.write(final_sales_team_row, final_sales_team_col + 5, '{0:,.2f}'.format(t_sales_team_paid_amt),
                            format7)
                sheet.write(final_sales_team_row, final_sales_team_col + 6, '{0:,.2f}'.format(t_sales_team_due_amt),
                            format7)

                sheet.merge_range(salesman_row, salesman_col, salesman_row + 1, salesman_col + 2,
                                  'Bill Person Ranking Summary ({0})'.format(end_date), format0)

                sheet.write(salesman_head_row, 0, 'Bill Person', format1)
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

            income_row = salesman_child_row + 5
            income_col = 0

            income_head_row = income_row + 2

            income_child_row = income_head_row + 1
            income_child_col = 0

            grand_total_income = 0

            sheet.merge_range(income_row, income_col, income_row + 1, income_col + 2,
                              'Income Summary ({0})'.format(end_date), format0)
            sheet.merge_range(income_head_row, income_col, income_head_row, income_col + 1, 'Particular', format1)
            sheet.write(income_head_row, 2, 'Balance', format2)
            sheet.merge_range(income_child_row, income_child_col, income_child_row, income_child_col + 1,
                              'Sale Income', format4)
            sheet.write(income_child_row, income_child_col + 2, '{0:,.2f}'.format(total_balance), format5)
            income_child_row = income_child_row + 1
            grand_total_income = grand_total_income + total_balance
            if data['form']['is_service_income']:
                sheet.merge_range(income_child_row, income_child_col, income_child_row, income_child_col + 1,
                                  'Service Income', format4)
                sheet.write(income_child_row, income_child_col + 2, '{0:,.2f}'.format(data['service_income']), format5)
                income_child_row = income_child_row + 1
                grand_total_income = grand_total_income + data['service_income']
            if data['form']['is_contracting_income']:
                sheet.merge_range(income_child_row, income_child_col, income_child_row, income_child_col + 1,
                                  'Contract Income', format4)
                sheet.write(income_child_row, income_child_col + 2, '{0:,.2f}'.format(data['contract_income']), format5)
                grand_total_income = grand_total_income + data['contract_income']
                income_child_row = income_child_row + 1

            final_income_row = income_child_row
            final_income_col = 0

            sheet.merge_range(final_income_row, final_income_col, final_income_row, final_income_col + 1, 'Total',
                              format8)
            sheet.write(final_income_row, final_income_col + 2, '{0:,.2f}'.format(grand_total_income),
                        format7)

        if report_type == '07':
            sheet.merge_range(0, 0, 1, 8, 'Sales Report ({0})'.format(end_date), format0)

            if data['partner_type']:
                sheet.merge_range(2, 4, 2, 7, 'Customer Type: {0}'.format(data['partner_type']), format1)
            else:
                sheet.merge_range(2, 4, 2, 8, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Date', format3)
            sheet.write(3, 1, 'Customer', format1)
            sheet.write(3, 2, 'Marketing Team Lead', format1)
            sheet.write(3, 3, 'Invoice', format3)
            sheet.write(3, 4, 'Branch Location', format3)
            sheet.write(3, 5, 'Bill Person', format3)
            sheet.write(3, 6, 'Debit', format2)
            sheet.write(3, 7, 'Credit', format2)
            sheet.write(3, 8, 'Balance', format2)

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
                sheet.write(row, col + 5, "", format6)
                sheet.write(row, col + 6, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit = total_debit + rec['total_debit']
                sheet.write(row, col + 7, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit = total_credit + rec['total_credit']
                sheet.write(row, col + 8, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance = total_balance + rec['total_balance']
                row = row + 1
                for line in rec['line_list']:
                    if invoice_name != line['invoice_name']:
                        sheet.write(row, col, "", format4)
                        sheet.write(row, col + 1, line['customer_name'], format4)
                        sheet.write(row, col + 2, line['marketing_team_lead'], format4)
                        sheet.write(row, col + 3, line['invoice_name'], format6)
                        sheet.write(row, col + 4, line['sales_team'], format6)
                        sheet.write(row, col + 5, line['salesperson_id'], format6)
                        sheet.write(row, col + 6, '{0:,.2f}'.format(line['debit']), format5)
                        sheet.write(row, col + 7, '{0:,.2f}'.format(line['credit']), format5)
                        sheet.write(row, col + 8, "", format5)
                        row = row + 1
                    invoice_name = line['invoice_name']

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 5, 'Total', format7)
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

            sheet.merge_range(sales_team_row, sales_team_col, sales_team_row + 1, sales_team_col + 6,
                              'Sales Team Summary ({0})'.format(end_date), format0)

            sheet.write(sales_team_head_row, 0, 'Branch Location', format1)
            sheet.write(sales_team_head_row, 1, 'Out Amount', format2)
            sheet.write(sales_team_head_row, 2, 'Return Amount', format2)
            sheet.write(sales_team_head_row, 3,
                        'Sales Discount', format2)
            sheet.write(sales_team_head_row, 4, 'Sold Amount', format2)
            sheet.write(sales_team_head_row, 5, 'Paid Amount', format2)
            sheet.write(sales_team_head_row, 6, 'Due Amount', format2)

            t_sales_team_sold_amt = 0
            t_sales_team_ret_amt = 0
            t_sales_team_sales_discount = 0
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
                sheet.write(sales_team_child_row, sales_team_child_col + 3,
                            '{0:,.2f}'.format(line.get('sales_discount', 0)), format5)
                t_sales_team_sales_discount = (
                    t_sales_team_sales_discount + line.get('sales_discount', 0)
                )
                sheet.write(sales_team_child_row, sales_team_child_col + 4, '{0:,.2f}'.format(line['net_amt']),
                            format5)
                t_sales_team_net_amt = t_sales_team_net_amt + line['net_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 5, '{0:,.2f}'.format(line['paid_amt']),
                            format5)
                t_sales_team_paid_amt = t_sales_team_paid_amt + line['paid_amt']
                sheet.write(sales_team_child_row, sales_team_child_col + 6, '{0:,.2f}'.format(line['due_amt']),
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
            sheet.write(final_sales_team_row, final_sales_team_col + 3,
                        '{0:,.2f}'.format(t_sales_team_sales_discount), format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 4, '{0:,.2f}'.format(t_sales_team_net_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 5, '{0:,.2f}'.format(t_sales_team_paid_amt),
                        format7)
            sheet.write(final_sales_team_row, final_sales_team_col + 6, '{0:,.2f}'.format(t_sales_team_due_amt),
                        format7)

            sheet.merge_range(salesman_row, salesman_col, salesman_row + 1, salesman_col + 2,
                              'Bill Person Ranking Summary ({0})'.format(end_date), format0)

            sheet.write(salesman_head_row, 0, 'Bill Person', format1)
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

            sheet.merge_range(0, 0, 1, 5, 'Sales Report ({0})'.format(end_date), format0)

            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 2, 'Categories: {0}'.format(data['categ_name']), format1)
                sheet.merge_range(2, 3, 2, 5, 'Customer Type: {0}'.format(partner_type), format1)
            else:
                sheet.merge_range(2, 0, 2, 2, 'Categories: All', format1)
                sheet.merge_range(2, 3, 2, 5, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Customer', format1)
            sheet.write(3, 1, 'Marketing Team Lead', format1)
            sheet.write(3, 2, 'Date', format3)
            sheet.write(3, 3, 'Debit', format2)
            sheet.write(3, 4, 'Credit', format2)
            sheet.write(3, 5, 'Balance', format2)

            total_debit_amt = 0
            total_credit_amt = 0
            total_balance_amt = 0

            row = 4
            col = 0

            for rec in data['customer_record_list']:
                sheet.write(row, col, rec['customer_name'], format4)
                sheet.write(row, col + 1, "", format6)
                sheet.write(row, col + 2, "", format6)
                sheet.write(row, col + 3, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit_amt = total_debit_amt + rec['total_debit']
                sheet.write(row, col + 4, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit_amt = total_credit_amt + rec['total_credit']
                sheet.write(row, col + 5, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance_amt = total_balance_amt + rec['total_balance']
                row = row + 1
                for line in rec['line_list']:
                    sheet.write(row, col, "", format4)
                    sheet.write(row, col + 1, line['marketing_team_lead'], format4)
                    sheet.write(row, col + 2,
                                datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime(
                                    '%d-%b-%Y'), format6)
                    sheet.write(row, col + 3, '{0:,.2f}'.format(line['debit']), format5)
                    sheet.write(row, col + 4, '{0:,.2f}'.format(line['credit']), format5)
                    sheet.write(row, col + 5, "", format5)
                    row = row + 1

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 2, 'Total', format7)
            sheet.write(final_row, final_col + 3, '{0:,.2f}'.format(total_debit_amt), format7)
            sheet.write(final_row, final_col + 4, '{0:,.2f}'.format(total_credit_amt), format7)
            sheet.write(final_row, final_col + 5, '{0:,.2f}'.format(total_balance_amt), format7)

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
                    sheet.merge_range(0, 0, 1, 12, "Location wise Sales Report", format0)

                    sheet.merge_range(2, 0, 2, 5, 'Location: {0}'.format(data['location_name']),
                                      format1)
                    sheet.merge_range(2, 6, 2, 12, 'Customer Type: {0}'.format(data['partner_type']), format2)

                    sheet.write(3, 0, 'SN', format3)
                    sheet.write(3, 1, 'Customer', format1)
                    sheet.write(3, 2, 'Marketing Team Lead', format1)
                    sheet.write(3, 3, 'Address', format1)
                    sheet.write(3, 4, 'Mobile', format1)
                    sheet.write(3, 5, 'Sales Qty.', format3)
                    sheet.write(3, 6, 'Sales Value', format2)
                    sheet.write(3, 7, 'Return Qty.', format3)
                    sheet.write(3, 8, 'Return Value', format2)
                    sheet.write(3, 9, 'Net Qty.', format3)
                    sheet.write(3, 10, 'Net Value', format2)
                    sheet.write(3, 11, 'Collection', format2)
                    sheet.write(3, 12, 'Due', format2)

                    sl_no = 1
                    total_sold_qty = 0
                    total_sold_amt = 0
                    total_ret_qty = 0
                    total_ret_amt = 0
                    total_net_qty = 0
                    total_net_amt = 0
                    total_paid_amt = 0
                    total_due_amt = 0

                    sheet.merge_range(row, col, row, col + 12, '{0}'.format(line[line2][0]['loc_name']), format1)

                    row = row + 1

                    for line3 in line[line2]:
                        sheet.write(row, col, sl_no, format6)
                        col = col + 1
                        sheet.write(row, col, line3['customer_name'], format4)
                        col = col + 1
                        sheet.write(row, col, line3['marketing_team_lead'], format4)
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

                    sheet.merge_range(total_row, total_col, total_row, total_col + 4, 'Total', format7)
                    total_col = total_col + 5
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

            sheet.merge_range(grand_row, grand_col, grand_row, grand_col + 4, 'Grand Total', format7)
            grand_col = grand_col + 5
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

    def sales_report_sql(self, start_date, end_date, partner_type, partner_id, category_id, product_id, salesperson_id,
                         crm_team_id, report_type, marketing_team_lead_id, sales_representative_id):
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
        marketing_team_lead_filter = ""
        sales_representative_filter = ""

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
        if marketing_team_lead_id:
            marketing_team_lead_filter = "AND so.marketing_team_lead_id = {0}".format(marketing_team_lead_id)
        if sales_representative_id:
            sales_representative_filter = "AND so.sales_representative_id = {0}".format(sales_representative_id)

        payment_method_filter = ""
        if report_type == '01' and self.sale_payment_method:
            payment_method_filter = "AND so.sale_payment_method = '{0}'".format(
                self.sale_payment_method)

        if report_type != '07':
            if report_type != '08':
                rtype = 'out_invoice\', \'out_refund'
            else:
                rtype = 'out_refund'
            data_head_sql = """
                            SELECT tbl1.partner_id, tbl1.customer_name, COALESCE(SUM(tbl1.total_debit), 0) AS total_debit, COALESCE(SUM(tbl2.total_credit), 0) AS total_credit
                            FROM(
                                SELECT amvl.partner_id as partner_id, rp.name AS customer_name,
                                    COALESCE(SUM(amv.amount_total_signed), 0) AS total_debit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                JOIN res_partner rp ON rp.id = amvl.partner_id
                                JOIN sale_order so ON so.id= amv.order_id
                                WHERE amv.state='posted'
                                AND amv.type in ('{0}')
                                AND rp.customer_rank > 0
                                AND DATE(amv.invoice_date) BETWEEN '{1}' AND '{2}'
                                AND amvl.account_internal_type = 'receivable'
                               {3} 
                               {4}
                               {5}
                               {6}
                               {7}
                               {8}
                               {9}
                                
                                GROUP BY amvl.partner_id, rp.name
                                ORDER BY rp.name
                            ) tbl1
                            LEFT JOIN (
                                SELECT amvl.partner_id, COALESCE(SUM(amvl.credit), 0) AS total_credit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                WHERE DATE(amv.date) BETWEEN '{1}' AND '{2}'
                                AND amvl.account_internal_type = 'receivable'
                                GROUP BY amvl.partner_id
                            ) tbl2 ON tbl2.partner_id = tbl1.partner_id
                            GROUP BY tbl1.partner_id, tbl1.customer_name
                            ORDER BY tbl1.customer_name
                            """.format(rtype, startDateFilter, end_date, marketing_team_lead_filter,
                                       sales_representative_filter, partnerFilter, salespersonFilter,
                                       salesTeamFilter,
                                       partnertypeFilter, payment_method_filter)
            self.env.cr.execute(data_head_sql)
            data_head_list = self.env.cr.dictfetchall()

            data_child_sql = """     
                        SELECT amvl.partner_id AS partner_id, rp.name AS customer_name, DATE(amv.invoice_date) AS invoice_date, amv.order_id AS order_id ,
                        amv.name AS invoice_name, amv.team_id AS sales_team, amv.invoice_user_id AS salesperson_id, amvl.product_id AS product_id, amvl.name AS product_name, COALESCE(amvl.quantity, 0) AS quantity, amvl.product_uom_id AS unit_id, 
                        amvl.price_unit AS price_unit, COALESCE((amvl.quantity * amvl.price_unit), 0) AS total_price,
                        COALESCE(amvl.discount, 0) AS discount,
                        COALESCE(SUM(amv.amount_total_signed), 0) AS debit,
                        COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS credit,
                        amv.type
                        FROM account_move amv
                        JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                        JOIN res_partner rp ON rp.id = amvl.partner_id
                        JOIN sale_order so ON so.id= amv.order_id
                        WHERE amv.state='posted'
                        AND amv.type in ('{0}')
                        AND DATE(amv.invoice_date) BETWEEN '{1}' AND '{2}'
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                       {3}
                       {4}
                       {5}
                       {6}
                       {7}
                       {8}
                       {9}
                       {10}
                        
                        GROUP BY amvl.partner_id, rp.name, amv.team_id, amv.invoice_user_id, DATE(amv.invoice_date), amv.type, amvl.product_id, amv.name, amvl.name,amv.order_id, amvl.quantity, amvl.product_uom_id, amvl.price_unit, amvl.discount
                        ORDER BY amv.name, rp.name, DATE(amv.invoice_date), amv.type
                        """.format(rtype, startDateFilter, end_date, marketing_team_lead_filter,
                                   sales_representative_filter, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter, payment_method_filter)
            self.env.cr.execute(data_child_sql)
            data_child_list = self.env.cr.dictfetchall()

            master_list = []

            for head_rec in data_head_list:
                line_list = []
                for child_rec in data_child_list:
                    if head_rec['partner_id'] == child_rec['partner_id']:
                        order = self.env['sale.order'].browse(child_rec['order_id'])
                        so_line = order.order_line.filtered(
                            lambda l: l.product_id.id == child_rec['product_id'])[:1]
                        pricelist_discount = so_line.pricelist_discount if so_line else 0.0
                        manual_discount = child_rec['discount']
                        total_price = child_rec['total_price']
                        manual_discount_amount = total_price * (manual_discount / 100.0)
                        if pricelist_discount and pricelist_discount != 100:
                            pricelist_discount_amount = total_price * (pricelist_discount / 100.0) / (
                                1 - pricelist_discount / 100.0)
                        else:
                            pricelist_discount_amount = 0.0
                        total_discount_amount = manual_discount_amount + pricelist_discount_amount
                        total_price_after_discount = total_price - manual_discount_amount
                        vals2 = {
                            'partner_id': child_rec['partner_id'],
                            'customer_name': child_rec['customer_name'],
                            'invoice_date': child_rec['invoice_date'],
                            'invoice_name': child_rec['invoice_name'],
                            'sales_team': self.env['crm.team'].browse(child_rec['sales_team']).name,
                            'marketing_team_lead': self.env['sale.order'].browse(
                                child_rec['order_id']).marketing_team_lead_id.name,
                            'sales_representative': self.env['sale.order'].browse(
                                child_rec['order_id']).sales_representative_id.name,
                            'salesperson_id': self.env['res.users'].browse(child_rec['salesperson_id']).name,
                            'product_code': self.env['product.product'].browse(child_rec['product_id']).product_code,
                            'product_name': child_rec['product_name'],
                            'quantity': child_rec['quantity'],
                            'unit_id': self.env['uom.uom'].browse(child_rec['unit_id']).name,
                            'price_unit': child_rec['price_unit'],
                            'total_price': child_rec['total_price'],
                            'pricelist_discount': pricelist_discount,
                            'manual_discount': manual_discount,
                            'total_discount_amount': total_discount_amount,
                            'total_price_after_discount': total_price_after_discount,
                            'debit': child_rec['debit'],
                            'credit': child_rec['credit'],
                            'is_refund': child_rec['type'] == 'out_refund'
                        }
                        line_list.append(vals2)
                # ---------
                customer_type = ''
                if self.env['res.partner'].browse(head_rec['partner_id']).mobile_customer_type == 'retail':
                    customer_type = 'Retail Customer'
                elif self.env['res.partner'].browse(head_rec['partner_id']).mobile_customer_type == 'distributor':
                    customer_type = 'Distributor/Reseller'
                elif self.env['res.partner'].browse(head_rec['partner_id']).mobile_customer_type == 'corporate':
                    customer_type = 'Corporate Customer'
                elif self.env['res.partner'].browse(head_rec['partner_id']).mobile_customer_type == 'vendor':
                    customer_type = 'Vendor/Supplier'
                elif self.env['res.partner'].browse(head_rec['partner_id']).mobile_customer_type == 'special':
                    customer_type = 'Special Discount'
                else:
                    pass
                vals = {
                    'partner_id': head_rec['partner_id'],
                    'partner_code': self.env['res.partner'].browse(
                        head_rec['partner_id']).partner_code,
                    'customer_name': head_rec['customer_name'],
                    'customer_type': customer_type,
                    'total_debit': head_rec['total_debit'],
                    'total_credit': head_rec['total_credit'],
                    'total_balance': head_rec['total_debit'] - head_rec['total_credit'],
                    'line_list': line_list
                }
                master_list.append(vals)
        else:
            if report_type != '08':
                rtype = 'out_invoice\', \'out_refund'
            else:
                rtype = 'out_refund'
            data_head_sql = """
                            SELECT tbl1.invoice_date, COALESCE(SUM(tbl1.total_debit), 0) AS total_debit, COALESCE(SUM(tbl2.total_credit), 0) AS total_credit
                            FROM(
                                SELECT DATE(amv.invoice_date) AS invoice_date,
                                    COALESCE(SUM(amv.amount_total_signed), 0) AS total_debit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                JOIN res_partner rp ON rp.id = amvl.partner_id
                                JOIN sale_order so ON so.id= amv.order_id
                                WHERE amv.state='posted'
                                AND amv.type in ('out_invoice', 'out_refund')
                                AND rp.customer_rank > 0
                                AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                               {2} {3} {4} {5} {6} {7}
                                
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
                            """.format(startDateFilter, end_date, partnerFilter, salespersonFilter,
                                       salesTeamFilter,
                                       partnertypeFilter, marketing_team_lead_filter, sales_representative_filter)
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
                            JOIN sale_order so ON so.id= amv.order_id
                            WHERE amv.state='posted'
                            AND amv.type in ('out_invoice', 'out_refund')
                            AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                            AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                            AND rp.customer_rank > 0
                           {2} {3} {4} {5} {6} {7} {8}
                            
                            GROUP BY amvl.partner_id, rp.name, amv.team_id, amv.invoice_user_id, DATE(amv.invoice_date), amv.type, amv.name
                            ORDER BY rp.name, DATE(amv.invoice_date), amv.type
                            """.format(startDateFilter, end_date, partnerFilter, productFilter,
                                       salespersonFilter,
                                       salesTeamFilter, partnertypeFilter, marketing_team_lead_filter,
                                       sales_representative_filter)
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
                            'marketing_team_lead': self.env['res.partner'].browse(
                                child_rec['partner_id']).marketing_team_lead_id.name,
                            'sales_representative': self.env['res.partner'].browse(
                                child_rec['partner_id']).sales_representative_id.name,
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
                        JOIN sale_order so ON so.id= amv.order_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('{9}')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                       {2} {3} {4} {5} {6} {7} {8} {10}
                        
                        GROUP BY amvl.name, amvl.product_id
                        ORDER BY amvl.name
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter, marketing_team_lead_filter,
                                   sales_representative_filter, rtype, payment_method_filter)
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
                        JOIN sale_order so ON so.id= amv.order_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('{9}')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                       {2} {3} {4} {5} {6} {7} {8} {10}
                       
                        GROUP BY amv.invoice_user_id
                        ORDER BY amv.invoice_user_id
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter, marketing_team_lead_filter,
                                   sales_representative_filter, rtype, payment_method_filter)
        self.env.cr.execute(salesperson_sql)
        salesperson_list = self.env.cr.dictfetchall()

        salesperson_cum_amt_sql = """
                                SELECT COALESCE(SUM((CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)), 0) AS net_sold_amt
                                FROM account_move amv
                                JOIN account_move_line amvl ON amvl.move_id = amv.id
                                JOIN res_partner rp ON rp.id = amv.partner_id
                                JOIN sale_order so ON so.id= amv.order_id
                                WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                AND amv.state = 'posted'
                                AND amv.type in ('{9}')
                                AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                                AND rp.customer_rank > 0
                               {2} {3} {4} {5} {6} {7} {8} {10}
                                
                               """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                          salesTeamFilter, partnertypeFilter, marketing_team_lead_filter,
                                          sales_representative_filter, rtype, payment_method_filter)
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
                        JOIN sale_order so ON so.id= amv.order_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('{9}')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.customer_rank > 0
                       {2} {3} {4} {5} {6} {7} {8} {10}
                        
                        GROUP BY ctm.name
                        ORDER BY ctm.name
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                   salesTeamFilter, partnertypeFilter, marketing_team_lead_filter,
                                   sales_representative_filter, rtype, payment_method_filter)
        self.env.cr.execute(salesteam_sql)
        salesteam_list = self.env.cr.dictfetchall()

        product_discount_map = {}
        team_discount_map = {}
        for rec in master_list:
            for line in rec.get('line_list') or []:
                if 'total_discount_amount' not in line:
                    continue
                sign = -1 if line.get('is_refund') else 1
                discount = sign * line['total_discount_amount']
                product_name = line.get('product_name')
                if product_name:
                    product_discount_map[product_name] = (
                        product_discount_map.get(product_name, 0) + discount
                    )
                sales_team = line.get('sales_team')
                if sales_team:
                    team_discount_map[sales_team] = (
                        team_discount_map.get(sales_team, 0) + discount
                    )

        for prod_vals in product_list:
            prod_vals['sales_discount'] = product_discount_map.get(
                prod_vals['product_name'], 0
            )

        for team_vals in salesteam_list:
            team_vals['sales_discount'] = team_discount_map.get(
                team_vals['team_name'], 0
            )

        customer_record_list = []

        if report_type == '03':
            customer_data_sql = """
                                SELECT amvl.partner_id as partner_id, rp.name AS customer_name, DATE(amv.invoice_date) AS invoice_date, 
                                SUM(COALESCE(amv.amount_total_signed, 0)) AS debit,
                                SUM(COALESCE(amv.amount_total_signed - amv.amount_residual_signed, 0)) AS credit
                                FROM account_move amv
                                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                                JOIN res_partner rp ON rp.id = amvl.partner_id
                                JOIN sale_order so ON so.id= amv.order_id
                                WHERE amv.state='posted'
                                AND amv.type in ('{6}')
                                AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                                AND amvl.account_internal_type = 'receivable'
                                AND rp.customer_rank > 0
                               {2} {3} {4} {5}
                                
                                GROUP BY amvl.partner_id, rp.name, DATE(amv.invoice_date), amv.type
                                ORDER BY rp.name, DATE(amv.invoice_date), amv.type
                                """.format(startDateFilter, end_date, partnerFilter, partnertypeFilter,
                                           marketing_team_lead_filter, sales_representative_filter, rtype)
            self.env.cr.execute(customer_data_sql)
            customer_data_list = self.env.cr.dictfetchall()

            for head_rec in data_head_list:
                line_list = []
                for customer_rec in customer_data_list:
                    if head_rec['partner_id'] == customer_rec['partner_id']:
                        vals2 = {
                            'partner_id': customer_rec['partner_id'],
                            'customer_name': customer_rec['customer_name'],
                            'marketing_team_lead': self.env['res.partner'].browse(
                                customer_rec['partner_id']).marketing_team_lead_id.name,
                            'sales_representative': self.env['res.partner'].browse(
                                customer_rec['partner_id']).sales_representative_id.name,
                            'invoice_date': customer_rec['invoice_date'],
                            'debit': customer_rec['debit'],
                            'credit': customer_rec['credit']
                        }
                        line_list.append(vals2)
                # ---------
                vals = {
                    'partner_id': head_rec['partner_id'],
                    'partner_code': self.env['res.partner'].browse(
                        head_rec['partner_id']).partner_code,
                    'customer_name': head_rec['customer_name'],
                    'customer_type': customer_type,
                    'total_debit': head_rec['total_debit'],
                    'total_credit': head_rec['total_credit'],
                    'total_balance': head_rec['total_debit'] - head_rec['total_credit'],
                    'line_list': line_list
                }
                customer_record_list.append(vals)

        print(customer_record_list)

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
                                    JOIN sale_order so ON so.id= amv.order_id
                                    WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                    AND amv.state = 'posted'
                                    AND amv.type in ('{9}')
                                    AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                                    AND rp.customer_rank > 0
                                   {2} {3} {4} {5} {6} {7} {8}
                                   
                                    GROUP BY amvl.name, amvl.product_id
                                    ORDER BY amvl.name
                                ) main_tbl
                                LEFT JOIN product_product pp ON pp.id = main_tbl.product_id
                                LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                LEFT JOIN product_category pc ON pc.id = pt.categ_id
                                GROUP BY pc.name
                                ORDER BY pc.name ASC
                                """.format(startDateFilter, end_date, partnerFilter, productFilter, salespersonFilter,
                                           salesTeamFilter, partnertypeFilter, marketing_team_lead_filter,
                                           sales_representative_filter, rtype)
            self.env.cr.execute(categ_summary_sql)
            categ_summary_list = self.env.cr.dictfetchall()

        service_income_ids = tuple(
            self.env['account.account'].sudo().search([('tag_ids.type', '=', 'service_income')]).ids)
        contract_income_ids = tuple(
            self.env['account.account'].sudo().search([('tag_ids.type', '=', 'contract_income')]).ids)

        service_domain = [('account_id', 'in', service_income_ids), ('parent_state', '=', 'posted'),
                          ('date', '<=', self.end_date)]
        contract_domain = [('account_id', 'in', contract_income_ids), ('parent_state', '=', 'posted'),
                           ('date', '<=', self.end_date)]
        if self.start_date:
            service_domain = service_domain + [('date', '>=', self.start_date)]
            contract_domain = contract_domain + [('date', '>=', self.start_date)]

        service_income = sum(self.env['account.move.line'].sudo().search(service_domain).mapped('balance'))
        contract_income = sum(self.env['account.move.line'].sudo().search(contract_domain).mapped('balance'))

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
            'partner_type': dict(self._fields['partner_type'].selection).get(self.partner_type),
            'service_income': service_income,
            'contract_income': contract_income
        }

        return data

    def location_wise_sales_report_sql(self, start_date, end_date, partner_type, partner_id, category_id, product_id,
                                       salesperson_id, crm_team_id, location_id, report_type, marketing_team_lead_id,
                                       sales_representative_id):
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

        data_sql = """
                    SELECT COALESCE(sl.id, 100000) AS loc_id, sl.name AS loc_name, rpm.name AS marketing_team_lead, main_tbl.partner_id, main_tbl.customer_name, main_tbl.address, main_tbl.mobile,
                    COALESCE(SUM(main_tbl.sold_qty), 0) AS sold_qty, COALESCE(SUM(main_tbl.ret_qty), 0) AS ret_qty, COALESCE(SUM(main_tbl.sold_amt), 0) AS sold_amt,
                    COALESCE(SUM(main_tbl.ret_amt), 0) AS ret_amt, COALESCE(SUM(main_tbl.net_amt), 0) AS net_amt, COALESCE(SUM(main_tbl.paid_amt), 0) AS paid_amt,
                    COALESCE(SUM(main_tbl.due_amt), 0) AS due_amt
                    FROM (
                        SELECT tbl3.loc_id, tbl3.marketing_team_lead_id, tbl3.sales_representative_id, tbl3.partner_id, tbl3.customer_name, tbl3.address, tbl3.mobile, COALESCE(SUM(tbl3.sold_qty), 0) AS sold_qty,
                            COALESCE(SUM(tbl3.ret_qty), 0) AS ret_qty, COALESCE(SUM(tbl3.sold_amt), 0) AS sold_amt, COALESCE(SUM(tbl3.ret_amt), 0) AS ret_amt,
                            COALESCE(SUM(tbl3.net_amt), 0) AS net_amt, COALESCE(SUM(tbl3.paid_amt), 0) AS paid_amt, COALESCE(SUM(tbl3.due_amt), 0) AS due_amt
                        FROM (
                            (SELECT amv.location_id AS loc_id, rp.marketing_team_lead_id, rp.sales_representative_id, rp.id AS partner_id, rp.name AS customer_name, rp.street AS address, rp.mobile AS mobile,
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

                            (SELECT amv.location_id AS loc_id, rp.marketing_team_lead_id,rp.sales_representative_id, rp.id AS partner_id, rp.name AS customer_name, rp.street AS address, rp.mobile AS mobile,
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
                        GROUP BY tbl3.loc_id, tbl3.partner_id, tbl3.marketing_team_lead_id,tbl3.sales_representative_id, tbl3.customer_name, tbl3.address, tbl3.mobile
                    ) main_tbl
                    LEFT JOIN stock_location sl ON sl.id = main_tbl.loc_id
                    LEFT JOIN res_users rum ON rum.id = main_tbl.marketing_team_lead_id
                    LEFT JOIN res_users rum_s ON rum_s.id = main_tbl.sales_representative_id
                    LEFT JOIN res_partner rpm ON rpm.id = rum.partner_id
                    GROUP BY sl.id, sl.name, main_tbl.partner_id, rpm.name, main_tbl.customer_name, main_tbl.address, main_tbl.mobile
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

        service_income_ids = tuple(
            self.env['account.account'].sudo().search([('tag_ids.type', '=', 'service_income')]).ids)
        contract_income_ids = tuple(
            self.env['account.account'].sudo().search([('tag_ids.type', '=', 'contract_income')]).ids)

        service_domain = [('account_id', 'in', service_income_ids), ('parent_state', '=', 'posted'),
                          ('date', '<=', self.end_date)]
        contract_domain = [('account_id', 'in', contract_income_ids), ('parent_state', '=', 'posted'),
                           ('date', '<=', self.end_date)]
        if self.start_date:
            service_domain = service_domain + [('date', '>=', self.start_date)]
            contract_domain = contract_domain + [('date', '>=', self.start_date)]

        service_income = sum(self.env['account.move.line'].sudo().search(service_domain).mapped('balance'))
        contract_income = sum(self.env['account.move.line'].sudo().search(contract_domain).mapped('balance'))

        data = {
            'model': 'sales.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'start_date': start_date,
            'end_date': end_date,
            'partner_type': dict(self._fields['partner_type'].selection).get(
                self.partner_type) if self.partner_type else 'All',
            'location_name': location_name,
            'service_income': service_income,
            'contract_income': contract_income
        }

        return data
