from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO
from odoo.exceptions import UserError


class PurchaseDetailReport(models.TransientModel):
    _name = "purchase.detail.report.wizard"
    _description = "Purchase Detail Report Wizard"

    file_data = fields.Binary('Purchase Report')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    currency_id = fields.Many2one('res.currency', string='Currency', readonly=True)
    report_type = fields.Selection([
        ('01', 'Bill Wise Summary'),
        ('02', 'Bill & Product Wise Detail'),
        ('03', 'Vendor & Date wise'),
        ('04', 'Category wise'),
        ('05', 'Category Summary wise'),
    ], string='Report Type', required=True, default='01')
    partner_id = fields.Many2one('res.partner', string='Vendor',
                                 domain="[('type', '=', 'contact'), ('active', '=', True), ('supplier_rank', '>', 0)]")
    category_id = fields.Many2one('product.category', string='Product Category')
    product_id = fields.Many2one('product.product', string='Product', help="Main Product",
                                 domain="[('purchase_ok', '=', True), ('state', '=', 'approve')]")
    referal_id = fields.Many2one('res.users', string='Purchase Referal')

    @api.onchange('category_id')
    def _onchange_category_id(self):
        domain = [('purchase_ok', '=', True), ('state', '=', 'approve')]
        if self.category_id:
            domain = domain + [('product_tmpl_id.categ_id', 'child_of', self.category_id.ids)]
        return {'domain': {
            'product_id': domain,
        }}

    def date_constrains(self, start_date, end_date):
        if start_date:
            start_date = start_date
        else:
            start_date = datetime.datetime.strptime('2000-01-01', '%Y-%m-%d').date()

        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def purchase_report_excel(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        partner_id = self.partner_id.id
        category_id = self.category_id.id
        product_id = self.product_id.id
        report_type = self.report_type
        referal_id = self.referal_id.id

        # get data from sql
        data = self.purchase_report_sql(start_date, end_date, partner_id, category_id, product_id, report_type, referal_id)

        start_date = datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        if start_date != '01-Jan-2000':
            date_range = start_date + " To " + end_date
        else:
            date_range = end_date
        file_name = "Purchase Report (%s).xlsx" % (end_date)
        file_pointer = BytesIO()

        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('left')
        format1.set_text_wrap()
        format1.set_border()

        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format2.set_align('right')
        format2.set_text_wrap()
        format2.set_border()

        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format3.set_align('center')
        format3.set_text_wrap()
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

        format7 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format7.set_border()

        sheet = workbook.add_worksheet('Purchase Report')

        report_type = data['form']['report_type']
        categ_name = data['categ_name']
        #
        # product_child_row = 0
        # product_head_row = 0
        if report_type == '01':

            sheet.merge_range(0, 0, 1, 8, 'Purchase Summarize Report ({0})'.format(date_range), format0)

            # if data['categ_name']:
            #     sheet.merge_range(2, 0, 2, 8, 'Categories: {0}'.format(data['categ_name']), format1)
            #     # sheet.merge_range(2, 7, 2, 11, 'Customer Type: {0}'.format(partner_type), format1)
            # else:
            #     sheet.merge_range(2, 0, 2, 8, 'Categories: All Categories', format1)

            sheet.write(2, 0, 'Vendor', format1)
            sheet.write(2, 1, 'Date', format3)
            sheet.write(2, 2, 'Purchase Order', format3)
            sheet.write(2, 3, 'Bill', format3)
            sheet.write(2, 4, 'LC No.', format3)
            sheet.write(2, 5, 'USD Rate', format2)
            sheet.write(2, 6, 'Debit', format2)
            sheet.write(2, 7, 'Credit', format2)
            sheet.write(2, 8, 'Balance', format2)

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
                sheet.write(row, col + 5, "", format5)
                sheet.write(row, col + 6, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit = total_debit + rec['total_debit']
                sheet.write(row, col + 7, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit = total_credit + rec['total_credit']
                sheet.write(row, col + 8, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance = total_balance + rec['total_balance']
                row = row + 1
                for line in rec['invoice_list']:
                    if line['po_name'] != None:
                        po_name = line['po_name'] + " (" + line['po_type'] + ")"
                    else:
                        po_name = ''
                    sheet.write(row, col, "", format4)
                    sheet.write(row, col + 1, datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format6)
                    sheet.write(row, col + 2, po_name, format6)
                    sheet.write(row, col + 3, line['invoice_name'], format6)
                    sheet.write(row, col + 4, line['lc_no'], format6)
                    sheet.write(row, col + 5, line['usd_rate'], format6)
                    sheet.write(row, col + 6, '{0:,.2f}'.format(line['debit']), format5)
                    sheet.write(row, col + 7, '{0:,.2f}'.format(line['credit']), format5)
                    sheet.write(row, col + 8, "", format5)
                    row = row + 1

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 5, 'Total', format7)
            sheet.write(final_row, final_col + 6, '{0:,.2f}'.format(total_debit), format7)
            sheet.write(final_row, final_col + 7, '{0:,.2f}'.format(total_credit), format7)
            sheet.write(final_row, final_col + 8, '{0:,.2f}'.format(total_balance), format7)

        if report_type == '02':

            sheet.merge_range(0, 0, 1, 13, 'Purchase Detail Report ({0})'.format(date_range), format0)

            # if data['categ_name']:
            #     sheet.merge_range(2, 0, 2, 13, 'Categories: {0}'.format(data['categ_name']), format1)
            #     # sheet.merge_range(2, 7, 2, 11, 'Customer Type: {0}'.format(partner_type), format1)
            # else:
            #     sheet.merge_range(2, 0, 2, 13, 'Categories: All Categories', format1)
            #     # sheet.merge_range(2, 7, 2, 13, 'Customer Type: All', format1)

            sheet.write(2, 0, 'Vendor', format1)
            sheet.write(2, 1, 'Date', format3)
            sheet.write(2, 2, 'Purchase Order', format3)
            sheet.write(2, 3, 'Bill', format3)
            sheet.write(2, 4, 'LC No.', format3)
            sheet.write(2, 5, 'Description', format3)
            sheet.write(2, 6, 'Qty', format2)
            sheet.write(2, 7, 'USD Price', format2)
            sheet.write(2, 8, 'Unit Price', format2)
            sheet.write(2, 9, 'USD Rate', format2)
            sheet.write(2, 10, 'Amount BDT', format2)
            sheet.write(2, 11, 'Debit', format2)
            sheet.write(2, 12, 'Credit', format2)
            sheet.write(2, 13, 'Balance', format2)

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
                sheet.write(row, col + 5, "", format5)
                sheet.write(row, col + 6, "", format5)
                sheet.write(row, col + 7, "", format5)
                sheet.write(row, col + 8, "", format5)
                sheet.write(row, col + 9, "", format5)
                sheet.write(row, col + 10, "", format5)
                sheet.write(row, col + 11, '{0:,.2f}'.format(rec['total_debit']), format5)
                total_debit = total_debit + rec['total_debit']
                sheet.write(row, col + 12, '{0:,.2f}'.format(rec['total_credit']), format5)
                total_credit = total_credit + rec['total_credit']
                sheet.write(row, col + 13, '{0:,.2f}'.format(rec['total_balance']), format5)
                total_balance = total_balance + rec['total_balance']
                row = row + 1

                for line in rec['invoice_list']:
                    if line['po_name'] != None:
                        po_name = line['po_name'] +" ("+line['po_type']+")"
                    else:
                        po_name = ''
                    sheet.write(row, col, "", format4)
                    sheet.write(row, col + 1, datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format6)
                    sheet.write(row, col + 2, po_name, format6)
                    sheet.write(row, col + 3, line['invoice_name'], format6)
                    sheet.write(row, col + 4, line['lc_no'], format6)
                    sheet.write(row, col + 5, "", format6)
                    sheet.write(row, col + 6, line['total_qty'], format6)
                    sheet.write(row, col + 7, line['total_qty_usd_price'], format6)
                    sheet.write(row, col + 8, "", format6)
                    sheet.write(row, col + 9, line['usd_rate'], format6)
                    sheet.write(row, col + 10, "", format5)
                    sheet.write(row, col + 11, '{0:,.2f}'.format(line['debit']), format5)
                    sheet.write(row, col + 12, '{0:,.2f}'.format(line['credit']), format5)
                    sheet.write(row, col + 13, "", format5)
                    row = row + 1
                    for list in line['line_list']:
                        sheet.write(row, col, "", format4)
                        sheet.write(row, col + 1, "", format6)
                        sheet.write(row, col + 2, "", format6)
                        sheet.write(row, col + 3, "", format6)
                        sheet.write(row, col + 4, "", format6)
                        sheet.write(row, col + 5, list['product_name'], format6)
                        sheet.write(row, col + 6, list['quantity'], format6)
                        sheet.write(row, col + 7, list['qty_usd_price'], format6)
                        sheet.write(row, col + 8, list['price_unit'], format6)
                        sheet.write(row, col + 9, "", format5)
                        sheet.write(row, col + 10, '{0:,.2f}'.format(list['total_price']), format5)
                        sheet.write(row, col + 11, "", format5)
                        sheet.write(row, col + 12, "", format5)
                        sheet.write(row, col + 13, "", format5)
                        row = row + 1

            final_row = row
            final_col = 0
            sheet.merge_range(final_row, final_col, final_row, final_col + 10, 'Total', format7)
            sheet.write(final_row, final_col + 11, '{0:,.2f}'.format(total_debit), format7)
            sheet.write(final_row, final_col + 12, '{0:,.2f}'.format(total_credit), format7)
            sheet.write(final_row, final_col + 13, '{0:,.2f}'.format(total_balance), format7)

            product_row = final_row + 5
            product_col = 0

            product_head_row = product_row + 2

            product_child_row = product_head_row + 1
            product_child_col = 0

            sheet.merge_range(product_row, product_col, product_row + 1, product_col + 6,
                              'Product Purchase Summary ({0})'.format(end_date), format0)

            sheet.write(product_head_row, 0, 'Product Name', format1)
            sheet.write(product_head_row, 1, 'In Qty', format2)
            sheet.write(product_head_row, 2, 'Return Qty', format2)
            sheet.write(product_head_row, 3, 'Purchase Qty', format2)
            sheet.write(product_head_row, 4, 'In Amount', format2)
            sheet.write(product_head_row, 5, 'Return Amount', format2)
            sheet.write(product_head_row, 6, 'Purchase Amount', format2)

            t_product_sold_qty = 0
            t_product_ret_qty = 0
            t_product_net_qty = 0
            t_product_sold_amt = 0
            t_product_ret_amt = 0
            t_product_net_amt = 0

            for product in data['product_list']:
                sheet.write(product_child_row, product_child_col, product['product_name'], format4)
                sheet.write(product_child_row, product_child_col + 1, '{0:,.3f}'.format(product['sold_qty']), format5)
                t_product_sold_qty = t_product_sold_qty + product['sold_qty']
                sheet.write(product_child_row, product_child_col + 2, '{0:,.3f}'.format(product['ret_qty']), format5)
                t_product_ret_qty = t_product_ret_qty + product['ret_qty']
                sheet.write(product_child_row, product_child_col + 3,
                            '{0:,.3f}'.format(product['sold_qty'] - product['ret_qty']), format5)
                t_product_net_qty = t_product_net_qty + (product['sold_qty'] - product['ret_qty'])
                sheet.write(product_child_row, product_child_col + 4, '{0:,.2f}'.format(product['sold_amt']), format5)
                t_product_sold_amt = t_product_sold_amt + product['sold_amt']
                sheet.write(product_child_row, product_child_col + 5, '{0:,.2f}'.format(product['ret_amt']), format5)
                t_product_ret_amt = t_product_ret_amt + product['ret_amt']
                sheet.write(product_child_row, product_child_col + 6, '{0:,.2f}'.format(product['net_amt']), format5)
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

        # if report_type in ('01','02'):
        #     sales_team_row = product_child_row + 5
        #     sales_team_col = 0
        #
        #     sales_team_head_row = sales_team_row + 2
        #
        #     sales_team_child_row = sales_team_head_row + 1
        #     sales_team_child_col = 0
        #
        #     ref_row = sales_team_child_row + 5
        #     ref_col = 0
        #
        #     ref_head_row = ref_row + 2
        #
        #     ref_child_row = ref_head_row + 1
        #     ref_child_col = 0
        #
        #     sheet.merge_range(ref_row, ref_col, ref_row + 1, ref_col + 2,
        #                       'Purchase Referal Summary ({0})'.format(end_date), format0)
        #
        #     sheet.write(ref_head_row, 0, 'Purchase Referal', format1)
        #     sheet.write(ref_head_row, 1, 'Total', format2)
        #
        #     t_ref_total_amt = 0
        #
        #     for line in data['referal_data_list']:
        #         sheet.write(ref_child_row, ref_child_col, line['referal_name'], format4)
        #         sheet.write(ref_child_row, ref_child_col + 1, '{0:,.2f}'.format(line['net_po_amt']),
        #                     format5)
        #         t_ref_total_amt = t_ref_total_amt + line['net_po_amt']
        #         ref_child_row = ref_child_row + 1
        #
        #     final_ref_row = ref_child_row
        #     final_ref_col = 0
        #
        #     sheet.write(final_ref_row, final_ref_col, 'Total', format7)
        #     sheet.write(final_ref_row, final_ref_col + 1, '{0:,.2f}'.format(t_ref_total_amt), format7)
        #
        #     product_head_row = 0 + 2
        #     product_child_row = product_head_row + 1
        #
        #     product_head_row = 0 + 2
        #     product_child_row = product_head_row + 1
        product_child_col = 0
        # vendor and date wise
        if report_type == "03":

            sheet.merge_range(0, 0, 1, 4, 'Purchase Report ({0})'.format(end_date), format0)

            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 2, 'Categories: {0}'.format(data['categ_name']), format1)
                # sheet.merge_range(2, 3, 2, 4, 'Customer Type: {0}'.format(partner_type), format1)
            else:
                sheet.merge_range(2, 0, 2, 2, 'Categories: All Categories', format1)
                sheet.merge_range(2, 3, 2, 4, 'Customer Type: All', format1)

            sheet.write(3, 0, 'Vendor', format1)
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
                    sheet.write(row, col + 1, datetime.datetime.strptime(str(line['invoice_date']), '%Y-%m-%d').strftime(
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

        # if report_type == '03':
        #     sheet.merge_range(0, 0, 1, 6, 'Product Purchase Summary ({0})'.format(date_range), format0)
        #
        #     sheet.write(product_head_row, 0, 'Product Name', format1)
        #     sheet.write(product_head_row, 1, 'In Qty', format2)
        #     sheet.write(product_head_row, 2, 'Return Qty', format2)
        #     sheet.write(product_head_row, 3, 'Purchase Qty', format2)
        #     sheet.write(product_head_row, 4, 'In Amount', format2)
        #     sheet.write(product_head_row, 5, 'Return Amount', format2)
        #     sheet.write(product_head_row, 6, 'Purchase Amount', format2)
        #
        #     t_product_sold_qty = 0
        #     t_product_ret_qty = 0
        #     t_product_net_qty = 0
        #     t_product_sold_amt = 0
        #     t_product_ret_amt = 0
        #     t_product_net_amt = 0
        #
        #     for product in data['product_list']:
        #         sheet.write(product_child_row, product_child_col, product['product_name'], format4)
        #         sheet.write(product_child_row, product_child_col + 1, '{0:,.3f}'.format(product['sold_qty']), format5)
        #         t_product_sold_qty = t_product_sold_qty + product['sold_qty']
        #         sheet.write(product_child_row, product_child_col + 2, '{0:,.3f}'.format(product['ret_qty']), format5)
        #         t_product_ret_qty = t_product_ret_qty + product['ret_qty']
        #         sheet.write(product_child_row, product_child_col + 3,
        #                     '{0:,.3f}'.format(product['sold_qty'] - product['ret_qty']), format5)
        #         t_product_net_qty = t_product_net_qty + (product['sold_qty'] - product['ret_qty'])
        #         sheet.write(product_child_row, product_child_col + 4, '{0:,.2f}'.format(product['sold_amt']), format5)
        #         t_product_sold_amt = t_product_sold_amt + product['sold_amt']
        #         sheet.write(product_child_row, product_child_col + 5, '{0:,.2f}'.format(product['ret_amt']), format5)
        #         t_product_ret_amt = t_product_ret_amt + product['ret_amt']
        #         sheet.write(product_child_row, product_child_col + 6, '{0:,.2f}'.format(product['net_amt']), format5)
        #         t_product_net_amt = t_product_net_amt + product['net_amt']
        #         product_child_row = product_child_row + 1
        #
        #     final_product_row = product_child_row
        #     final_product_col = 0
        #
        #     sheet.write(final_product_row, final_product_col, 'Total', format7)
        #     sheet.write(final_product_row, final_product_col + 1, '{0:,.3f}'.format(t_product_sold_qty), format7)
        #     sheet.write(final_product_row, final_product_col + 2, '{0:,.3f}'.format(t_product_ret_qty), format7)
        #     sheet.write(final_product_row, final_product_col + 3, '{0:,.3f}'.format(t_product_net_qty), format7)
        #     sheet.write(final_product_row, final_product_col + 4, '{0:,.2f}'.format(t_product_sold_amt), format7)
        #     sheet.write(final_product_row, final_product_col + 5, '{0:,.2f}'.format(t_product_ret_amt), format7)
        #     sheet.write(final_product_row, final_product_col + 6, '{0:,.2f}'.format(t_product_net_amt), format7)
        if report_type == '04':
            if categ_name:
                sheet.merge_range(0, 0, 1, 6,
                                  'Category wise Product Purchase Summary ({0})'.format(end_date), format0)
                sheet.merge_range(2, 0, 2, 3, 'Categories: {0} '.format(categ_name), format1)

                # if data['partner_type']:
                #     sheet.merge_range(2, 5, 2, 6, 'Customer Type: {0}'.format(partner_type), format1)
                # else:
                #     sheet.merge_range(2, 5, 2, 6, 'Customer Type: All', format1)

                sheet.write(3, 0, 'Product Name', format1)
                sheet.write(3, 1, 'Out Qty', format2)
                sheet.write(3, 2, 'Return Qty', format2)
                sheet.write(3, 3, 'Sold Qty', format2)
                sheet.write(3, 4, 'Out Amount', format2)
                sheet.write(3, 5, 'Return Amount', format2)
                sheet.write(3, 6, 'Sold Amount', format2)

            else:
                sheet.merge_range(0, 0, 1, 7,
                                  'Category wise Product Purchase Summary ({0})'.format(end_date), format0)

                sheet.merge_range(2, 0, 2, 4, 'Categories: All Categories', format1)

                # if data['partner_type']:
                #     sheet.merge_range(2, 5, 2, 7, 'Customer Type: {0}'.format(partner_type), format1)
                # else:
                #     sheet.merge_range(2, 5, 2, 7, 'Customer Type: All', format1)

                sheet.write(3, 0, 'Category Name', format1)
                sheet.write(3, 1, 'Product Name', format1)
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
                if categ_name:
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

            if categ_name:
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
                              'Category wise Purchase Summary ({0})'.format(end_date), format0)
            if data['categ_name']:
                sheet.merge_range(2, 0, 2, 3, 'Category: {0}'.format(data['categ_name']), format1)
            else:
                sheet.merge_range(2, 0, 2, 3, 'Category: All Categories', format1)

            sheet.write(3, 0, 'Product Category', format1)
            sheet.write(3, 1, 'In Qty', format2)
            sheet.write(3, 2, 'Return Qty', format2)
            sheet.write(3, 3, 'Purchase Qty', format2)
            sheet.write(3, 4, 'In Amount', format2)
            sheet.write(3, 5, 'Return Amount', format2)
            sheet.write(3, 6, 'Purchase Amount', format2)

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
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 1, round(line['purchase_qty'], 3), format5)
                t_product_sold_qty = t_product_sold_qty + line['purchase_qty']
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 2, round(line['ret_qty'], 3), format5)
                t_product_ret_qty = t_product_ret_qty + line['ret_qty']
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 3,
                            round(line['purchase_qty'] - line['ret_qty'], 3), format5)
                t_product_net_qty = t_product_net_qty + (line['purchase_qty'] - line['ret_qty'])
                sheet.write(cat_wise_prod_row, cat_wise_prod_col + 4, round(line['purchase_amt'], 2), format5)
                t_product_sold_amt = t_product_sold_amt + line['purchase_amt']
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

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Purchase Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=purchase.detail.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def purchase_detail_report_pdf(self):
        if self.start_date:
            start_date = self.start_date
        else:
            start_date = datetime.datetime.strptime('2000-01-01', '%Y-%m-%d').date()

        if start_date > self.end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        partner_id = self.partner_id.id
        category_id = self.category_id.id
        product_id = self.product_id.id
        report_type = self.report_type
        referal_id = self.referal_id.id

        # get data from sql
        data = self.purchase_report_sql(start_date, end_date, partner_id, category_id, product_id, report_type,
                                        referal_id)

        return self.env.ref(
            'custom_purchase_order.purchase_detail_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                            data=data)

    def purchase_report_sql(self, start_date, end_date, partner_id, category_id, product_id, report_type, referal_id):
        # start_date = datetime.datetime.strptime(str(start_date), '%d-%b-%Y').strftime('%d-%b-%Y')
        # end_date = datetime.datetime.strptime(str(end_date), '%d-%b-%Y').strftime('%d-%b-%Y')

        product_domain = [('purchase_ok', '=', True), ('state', '=', 'approve')]

        if category_id and not product_id:
            product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id)]

        if category_id and product_id:
            product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id), ('id', '=', product_id)]
        product_ids = tuple(self.env['product.product'].search(product_domain).ids)
        categ_name = ''
        if len(product_ids) < 1:
            raise UserError(_('No product Available.'))

        if category_id:
            categ_name = self.category_id.name

        startDateFilter = ""
        partnerFilter = ""
        referalFilter = ""

        if start_date:
            startDateFilter = "%s" % start_date

        if partner_id:
            partnerFilter = "AND amvl.partner_id = {0}".format(partner_id)

        if len(product_ids) > 1:
            productFilter = "AND amvl.product_id IN {0}".format(product_ids)
        else:
            productFilter = "AND amvl.product_id = {0}".format(product_ids[0])
        if referal_id:
            referalFilter = "AND po.purchase_referal = {0}".format(referal_id)
        data_head_sql = """
                        SELECT tbl1.partner_id, tbl1.customer_name, SUM(tbl1.total_debit) AS total_debit, SUM(tbl2.total_credit) AS total_credit
                        FROM(
                            SELECT amv.partner_id as partner_id, rp.name AS customer_name,
                                COALESCE(SUM((amv.amount_total_signed * -1) - (amv.amount_residual_signed * -1)), 0) AS total_debit
                            FROM account_move amv
                            JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                            JOIN purchase_order po ON amv.po_id = po.id
                            JOIN res_partner rp ON rp.id = amv.partner_id
                            WHERE amv.state='posted'
                            AND amv.type in ('in_invoice', 'in_refund')
                            AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                            AND amvl.account_internal_type = 'payable'
                            {2}  AND rp.supplier_rank > 0
                            GROUP BY amv.partner_id, rp.name
                            ORDER BY rp.name
                        ) tbl1
                        LEFT JOIN (
                            SELECT amv.partner_id, COALESCE(SUM(amvl.credit), 0) AS total_credit
                            FROM account_move amv
                            JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                            WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                            AND amvl.account_internal_type = 'payable'
                            GROUP BY amv.partner_id
                        ) tbl2 ON tbl2.partner_id = tbl1.partner_id
                        GROUP BY tbl1.partner_id, tbl1.customer_name
                        ORDER BY tbl1.customer_name
                        """.format(startDateFilter, end_date, partnerFilter, referalFilter)
        self.env.cr.execute(data_head_sql)
        data_head_list = self.env.cr.dictfetchall()
        for rec in data_head_list:
            data_child_sql = """     
                               SELECT amv.id,amv.name as invoice_name,(amv.amount_total_signed * -1) as credit, po.name as po_name, po.po_type, COALESCE(po.usd_rate, 0) as usd_rate, amv.lc_no,
                               ((amv.amount_total_signed * -1) - (amv.amount_residual_signed * -1)) as debit,amv.invoice_date,rp.name as customer_name FROM account_move amv
                               left join res_partner rp ON rp.id = amv.partner_id
                               left join purchase_order po ON po.id = amv.po_id
                               WHERE amv.state='posted' {4}
                               AND amv.type in ('in_invoice', 'in_refund')
                               AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}' and
                               amv.partner_id = {2} AND rp.supplier_rank > 0
                               ORDER BY amv.name desc
                                   """.format(startDateFilter, end_date, rec['partner_id'], productFilter,
                                              referalFilter)
            self.env.cr.execute(data_child_sql)
            data_child_list = self.env.cr.dictfetchall()
            rec['invoice_list'] = data_child_list
            if rec['total_debit'] == None:
                rec['total_debit'] = 0
            if rec['total_credit'] == None:
                rec['total_credit'] = 0
            rec['total_balance'] = rec['total_debit'] - rec['total_credit']

            for head_rec in data_child_list:
                if category_id and product_id:
                    product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id), ('id', '=', product_id)]

                line_ids = tuple(self.env['account.move.line'].search(
                    [('move_id', '=', head_rec['id']), ('account_internal_type', '!=', 'payable')]).ids)
                line_list = []
                total_qty_usd_price = 0
                total_qty = 0
                for child_rec in line_ids:
                    move_line_id = self.env['account.move.line'].browse(child_rec)
                    vals2 = {
                        'product_name': move_line_id.name,
                        'quantity': move_line_id.quantity,
                        'unit_id': self.env['uom.uom'].browse(move_line_id.product_uom_id.id).name,
                        'price_unit': move_line_id.price_unit,
                        'total_price': move_line_id.price_total,
                        'qty_usd_price': move_line_id.purchase_line_id.qty_usd_price
                    }
                    total_qty_usd_price += move_line_id.purchase_line_id.qty_usd_price
                    total_qty += move_line_id.quantity
                    line_list.append(vals2)
                    head_rec['line_list'] = line_list
                    head_rec['total_qty_usd_price'] = total_qty_usd_price
                    head_rec['total_qty'] = total_qty

        customer_data_sql = """
                            SELECT amvl.partner_id as partner_id, rp.name AS customer_name, DATE(amv.invoice_date) AS invoice_date, 
                            SUM(COALESCE(amv.amount_total_signed, 0)) AS debit,
                            SUM(COALESCE(amv.amount_total_signed - amv.amount_residual_signed, 0)) AS credit
                            FROM account_move amv
                            JOIN purchase_order po ON amv.po_id = po.id
                            JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                            JOIN res_partner rp ON rp.id = amvl.partner_id
                            WHERE amv.state='posted'
                            AND amv.type in ('in_invoice', 'in_refund')
                            AND DATE(amv.invoice_date) BETWEEN '{0}' AND '{1}'
                            AND amvl.account_internal_type = 'payable'
                            {2} {3} AND rp.supplier_rank > 0
                            GROUP BY amvl.partner_id, rp.name, DATE(amv.invoice_date), amv.type
                            ORDER BY rp.name, DATE(amv.invoice_date), amv.type
                            """.format(startDateFilter, end_date, partnerFilter, referalFilter)
        self.env.cr.execute(customer_data_sql)
        customer_data_list = self.env.cr.dictfetchall()
        product_list = []
        product_sql = """
                        SELECT
                            amvl.product_id AS product_id,
                            amvl.name AS product_name,
                            SUM(CASE WHEN amv.type = 'in_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS sold_qty,
                            SUM(CASE WHEN amv.type = 'in_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS ret_qty,
                            SUM(CASE WHEN amv.type = 'in_invoice' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS sold_amt,
                            SUM(CASE WHEN amv.type = 'in_refund' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS ret_amt,
                            SUM(COALESCE(amv.amount_total_signed, 0)) AS net_amt,
                            COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) as paid_amt,
                            COALESCE(SUM(amv.amount_residual_signed), 0) as due_amt
                        FROM account_move amv
                        JOIN account_move_line amvl ON amvl.move_id = amv.id
                        JOIN purchase_order po ON amv.po_id = po.id
                        JOIN res_partner rp ON rp.id = amv.partner_id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('in_invoice','in_refund')
                        AND amvl.account_internal_type IN ('other')
                        {2} {3} {4} AND rp.supplier_rank > 0
                        GROUP BY amvl.name, amvl.product_id
                        ORDER BY amvl.name
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, referalFilter)
        self.env.cr.execute(product_sql)
        product_dict = self.env.cr.dictfetchall()

        for prod in product_dict:
            prod_vals = {
                'category_name': self.env['product.product'].browse(prod['product_id']).categ_id.name,
                'product_name': self.env['product.product'].browse(prod['product_id']).display_name,
                'sold_qty': prod['sold_qty'],
                'ret_qty': prod['ret_qty'],
                'sold_amt': prod['sold_amt'],
                'ret_amt': prod['ret_amt'],
                'net_amt': prod['net_amt'],
                'paid_amt': prod['paid_amt'],
                'due_amt': prod['due_amt'],
            }
            product_list.append(prod_vals)

        customer_record_list = []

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
                                SELECT pc.name AS categ_name, COALESCE(SUM(main_tbl.purchase_qty), 0) AS purchase_qty, COALESCE(SUM(main_tbl.ret_qty), 0) AS ret_qty,
                                COALESCE(SUM(main_tbl.purchase_amt), 0) AS purchase_amt, COALESCE(SUM(main_tbl.ret_amt), 0) AS ret_amt, COALESCE(SUM(main_tbl.net_amt), 0) AS net_amt,
                                COALESCE(SUM(main_tbl.paid_amt), 0) AS paid_amt, COALESCE(SUM(main_tbl.due_amt), 0) AS due_amt
                                FROM (
                                    SELECT
                                        amvl.product_id AS product_id,
                                        amvl.name AS product_name,
                                        SUM(CASE WHEN amv.type = 'in_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS purchase_qty,
                                        SUM(CASE WHEN amv.type = 'in_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) AS ret_qty,
                                        SUM(CASE WHEN amv.type = 'in_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS purchase_amt,
                                        SUM(CASE WHEN amv.type = 'in_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) AS ret_amt,
                                        SUM((CASE WHEN amv.type = 'in_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'in_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)) AS net_amt,
                                        COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS paid_amt,
                                        COALESCE(SUM(amv.amount_residual_signed), 0) AS due_amt
                                    FROM account_move amv
                                    JOIN account_move_line amvl ON amvl.move_id = amv.id
                                    JOIN purchase_order po ON amv.po_id = po.id
                                    JOIN res_partner rp ON rp.id = amv.partner_id
                                    WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                                    AND amv.state = 'posted'
                                    AND amv.type in ('in_invoice','in_refund')
                                    AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                                    AND rp.supplier_rank > 0
                                    {2} {3} {4}
                                    GROUP BY amvl.name, amvl.product_id
                                    ORDER BY amvl.name
                                ) main_tbl
                                LEFT JOIN product_product pp ON pp.id = main_tbl.product_id
                                LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                LEFT JOIN product_category pc ON pc.id = pt.categ_id
                                GROUP BY pc.name
                                ORDER BY pc.name ASC
                                """.format(startDateFilter, end_date, partnerFilter, productFilter, referalFilter)
            self.env.cr.execute(categ_summary_sql)
            categ_summary_list = self.env.cr.dictfetchall()

        referal_sql = """
                        SELECT po.purchase_referal AS purchase_referal_id,
                            COALESCE(SUM((CASE WHEN amv.type = 'in_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - (CASE WHEN amv.type = 'in_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)), 0) AS net_po_amt
                        FROM account_move amv
                        JOIN account_move_line amvl ON amvl.move_id = amv.id
                        JOIN res_partner rp ON rp.id = amv.partner_id
                        JOIN purchase_order po ON amv.po_id = po.id
                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                        AND amv.state = 'posted'
                        AND amv.type in ('in_invoice','in_refund')
                        AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                        AND rp.supplier_rank > 0
                        {2} {3} {4}
                        GROUP BY po.purchase_referal
                        ORDER BY po.purchase_referal
                        """.format(startDateFilter, end_date, partnerFilter, productFilter, referalFilter)
        self.env.cr.execute(referal_sql)
        referal_list = self.env.cr.dictfetchall()

        referal_data_list = []

        for rec in referal_list:
            vals = {
                'referal_name': self.env['res.users'].browse(rec['purchase_referal_id']).name,
                'net_po_amt': rec['net_po_amt'],
            }
            referal_data_list.append(vals)

        data = {
            'model': 'purchase.detail.report.wizard',
            'form': self.read()[0],
            'csr': data_head_list,
            'product_list': product_list,
            'referal_data_list': referal_data_list,
            'customer_record_list': customer_record_list,
            'categ_summary_list': categ_summary_list,
            'start_date': start_date,
            'end_date': end_date,
            'categ_name': categ_name,
        }

        return data
