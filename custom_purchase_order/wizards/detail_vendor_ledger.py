import datetime
from odoo import fields, models, _
from odoo.exceptions import ValidationError
try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class DetailCustomerLedger(models.TransientModel):
    _name = "detail.vendor.ledger"
    _description = "Detail Vendor Ledger"

    file_data = fields.Binary('Vendor Ledger Report')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    customer = fields.Many2one('res.partner', string='Vendor', domain="[('active', '=', True), (('supplier_rank', '>', 0))]")
    product = fields.Many2one('product.product', string='Product', help="Main Product")
    sales_person = fields.Many2one('res.users', string='Purchase Referal', readonly=False)

    def date_constrains(self, start_date, end_date):
        if start_date:
            start_date = start_date
        else:
            start_date = datetime.datetime.strptime('2000-01-01', '%Y-%m-%d').date()

        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def detail_vendor_ledger_excel(self):
        date = self.date_constrains(self.from_date, self.to_date)
        start_date = date[0]
        end_date = date[1]

        # get data from sql
        data = self.detail_vendor_ledger_pdf('excel')

        start_date = datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        date_range = start_date + " To " + end_date
        file_pointer = BytesIO()
        file_name = "Detail Vendor Ledger Report.xlsx"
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

        sheet = workbook.add_worksheet('Sales Report')

        # vendor ledger ==================================
        sheet.merge_range(0, 0, 1, 10, 'Detailed Vendor Ledger ({0})'.format(date_range), format0)

        sheet.write(2, 0, 'Vendor', format1)
        sheet.write(2, 1, 'Date', format3)
        sheet.write(2, 2, 'Bill', format3)
        sheet.write(2, 3, 'Description', format3)
        sheet.write(2, 4, 'Qty', format2)
        sheet.write(2, 5, 'Unit Price', format2)
        sheet.write(2, 6, 'Total Price', format2)
        sheet.write(2, 7, 'Debit', format2)
        sheet.write(2, 8, 'Credit', format2)
        sheet.write(2, 9, 'Balance', format2)

        total_debit = 0
        total_credit = 0
        total_balance = 0

        row = 4
        col = 0

        for rec in data['csr']:
            sheet.write(row, col, rec['customer_name'], format4)
            sheet.write(row, col + 1, rec['invoice_date'], format6)
            sheet.write(row, col + 2, rec['invoice_no'], format6)
            sheet.write(row, col + 3, rec['product_name'], format6)
            sheet.write(row, col + 4, rec['quantity'], format5)
            sheet.write(row, col + 5, rec['unit_price'], format5)
            sheet.write(row, col + 6, rec['total_price'], format5)
            if rec['debit'] != 0:
                sheet.write(row, col + 7, rec['debit'], format5)
                if rec['debit']:
                    total_debit = total_debit + rec['debit']
            else:
                sheet.write(row, col + 7, 0, format5)
            if rec['credit'] != 0:
                sheet.write(row, col + 8, rec['credit'], format5)
                if rec['credit']:
                    total_credit = total_credit + rec['credit']
            else:
                sheet.write(row, col + 8, 0, format5)
            if rec['balance'] != 0:
                sheet.write(row, col + 9, rec['balance'], format5)
                if rec['balance']:
                    total_balance = total_balance + int(rec['balance'])
            else:
                sheet.write(row, col + 9, 0, format5)

            row = row + 1

        final_row = row
        final_col = 0
        total_debit_final = total_debit/2
        total_credit_final = total_credit/2
        total_balance_final = total_balance/2
        sheet.merge_range(final_row, final_col, final_row, final_col + 7, 'Total', format7)
        sheet.write(final_row, final_col + 8, '{0:,.2f}'.format(total_debit_final), format7)
        sheet.write(final_row, final_col + 9, '{0:,.2f}'.format(total_credit_final), format7)
        sheet.write(final_row, final_col + 10, '{0:,.2f}'.format(total_balance_final), format7)

        # product purchase summary  ==========================================
        product_row = final_row + 3
        sheet.merge_range(product_row, 0, product_row, 6, 'Product Purchase Summary ({0})'.format(date_range), format0)

        sheet.write(product_row+1, 0, 'Product Name', format1)
        sheet.write(product_row+1, 1, 'In Qty', format3)
        sheet.write(product_row+1, 2, 'Return Qty', format3)
        sheet.write(product_row+1, 3, 'Purchase Qty', format3)
        sheet.write(product_row+1, 4, 'In Amount', format3)
        sheet.write(product_row+1, 5, 'Return Amount', format2)
        sheet.write(product_row+1, 6, 'Purchase Amount', format2)
        new_row = product_row + 2
        for rec in data['pro_sale']:
            sheet.write(new_row, col, rec['product_name'], format4)
            sheet.write(new_row, col + 1, rec['out_qty'], format6)
            sheet.write(new_row, col + 2, rec['return_qty'], format6)
            sheet.write(new_row, col + 3, rec['sold_qty'], format6)
            sheet.write(new_row, col + 4, rec['out_amount'], format6)
            sheet.write(new_row, col + 5, rec['return_amount'], format5)
            sheet.write(new_row, col + 6, rec['sold_amount'], format5)
            new_row = new_row + 1
        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Purchase Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=detail.vendor.ledger&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def detail_vendor_ledger_pdf(self, excel=None):
        self.date_constrains(self.from_date, self.to_date)
        from_date = self._context.get('from_date', None)
        to_date = self._context.get('to_date', None)
        customer = self._context.get('customer', None)
        product = self._context.get('product', None)
        sales_person = self._context.get('sales_person', None)
        product_sale_report_dict = dict()
        product_sale_report_list = list()

        sales_person_ranking_dict = dict()
        sales_person_ranking_list = list()
        total_debit = 0
        total_credit = 0
        total_balance = 0
        grand_total_sale = 0

        inv_obj = self.env['account.move'].sudo()
        # so_obj = self.env['sale.order'].sudo()
        partner_obj = self.env['res.partner'].sudo()
        search_domain = [('state', '=', 'posted')]
        if from_date:
            search_domain.append(('invoice_date', ">=", from_date))
            search_domain.append(('type', 'in', ['in_invoice', 'in_refund', 'in_receipt']))
        if to_date:
            search_domain.append(('invoice_date', "<=", to_date))
        if customer:
            search_domain.append(('partner_id', '=', customer))
        if sales_person:
            search_domain.append(('invoice_user_id', '=', sales_person))

        invs = inv_obj.search(search_domain, order='create_date DESC')

        """
        partner_orders = {4736: [2440], 4734: [2407]}
        """
        partner_invs = dict()
        for inv in invs:

            if inv.partner_id.id in partner_invs:
                if product:
                    for inv_line in inv.invoice_line_ids:
                        if product == inv_line.product_id.id:
                            partner_invs[inv.partner_id.id].append(inv.id)
                            break
                else:
                    partner_invs[inv.partner_id.id].append(inv.id)
            else:
                if product:
                    for inv_line in inv.invoice_line_ids:
                        if product == inv_line.product_id.id:
                            partner_invs[inv.partner_id.id] = [inv.id]
                            break
                else:
                    partner_invs[inv.partner_id.id] = [inv.id]
        customer_invs_list = list()
        for partner in partner_invs:
            debit = 0
            credit = 0

            inv_list = inv_obj.browse(sorted(partner_invs[partner]))

            for inv in inv_list:
                if inv.type == 'in_invoice':
                    debit += inv.amount_total
                elif inv.type == 'in_refund':
                    credit += inv.amount_total

                for payment in inv_obj.search([('ref', '=', inv.name)]):
                    credit += payment.amount_total

            balance = debit - credit

            total_debit += debit
            total_credit += credit
            total_balance += balance

            # so_list.reverse()
            customer = partner_obj.browse(partner)
            vals = {
                'order_id': '',
                'order_name': '',
                'order_date': '',
                'customer_name': customer.name,
                'invoice_no': '',
                'invoice_date': '',
                'sales_person': '',
                'product_name': '',
                'quantity': '',
                'unit_price': '',
                'total_price': '',
                'debit': debit,
                'credit': credit,
                'balance': balance
            }
            customer_invs_list.append(vals)

            for inv in inv_list:

                # invoices = inv_obj.search([('invoice_origin', '=', order.name)], order='create_date ASC')
                # for invoice in order.invoice_ids:
                # for invoice in invoices:

                vals = {
                    'order_id': '',
                    'order_name': inv.name,
                    'order_date': '',
                    'customer_name': '',
                    'invoice_no': inv.name,
                    'invoice_date': inv.date.strftime('%d-%b-%Y'),
                    'sales_person': inv.invoice_user_id.name,
                    'product_name': '',
                    'quantity': '',
                    'unit_price': '',
                    'total_price': '',
                    'debit': inv.amount_total if inv.type == 'in_invoice' else 0,
                    'credit': inv.amount_total if inv.type == 'in_refund' else 0,
                    'balance': ''
                }

                customer_invs_list.append(vals)

                # sales_person_ranking_dict
                if inv.invoice_user_id.id in sales_person_ranking_dict:
                    debit = inv.amount_total if inv.type == 'in_invoice' else 0
                    credit = inv.amount_total if inv.type == 'in_refund' else 0
                    total_sale = sales_person_ranking_dict[inv.invoice_user_id.id]['debit'] - \
                                 sales_person_ranking_dict[inv.invoice_user_id.id]['credit']
                    # grand_total_sale += total_sale

                    sales_person_ranking_dict[inv.invoice_user_id.id]['debit'] += debit
                    sales_person_ranking_dict[inv.invoice_user_id.id]['credit'] += credit
                    sales_person_ranking_dict[inv.invoice_user_id.id]['total_sale'] = total_sale

                else:
                    debit = inv.amount_total if inv.type == 'in_invoice' else 0
                    credit = inv.amount_total if inv.type == 'in_refund' else 0

                    total_sale = debit - credit
                    # grand_total_sale += total_sale

                    sales_person_ranking_dict[inv.invoice_user_id.id] = {
                        'sales_person_id': inv.invoice_user_id.id,
                        'sales_person_name': inv.invoice_user_id.name,
                        'debit': debit,
                        'credit': credit,
                        'total_sale': total_sale,
                        'percentage': 0
                    }

                for product in inv.invoice_line_ids:

                    vals = {
                        'order_id': '',
                        'order_name': '',
                        'order_date': '',
                        'customer_name': '',
                        'invoice_no': '',
                        'invoice_date': '',
                        'sales_person': '',
                        'product_name': product.product_id.name,
                        'quantity': str(product.quantity)+" "+str(product.product_uom_id.name) if product.product_uom_id else '',
                        'unit_price': product.price_unit,
                        'total_price': product.price_subtotal,
                        'debit': '',
                        'credit': '',
                        'balance': ''
                    }

                    customer_invs_list.append(vals)

                    # product_sale_report_dict
                    if product.product_id.id in product_sale_report_dict:

                        out_qty = product.quantity if inv.type == 'in_invoice' else 0
                        return_qty = product.quantity if inv.type == 'in_refund' else 0

                        out_amount = out_qty * product.price_unit if inv.type == 'in_invoice' else 0
                        return_amount = out_qty * product.price_unit if inv.type == 'in_refund' else 0

                        product_sale_report_dict[product.product_id.id]['out_qty'] += out_qty
                        product_sale_report_dict[product.product_id.id]['return_qty'] += return_qty
                        product_sale_report_dict[product.product_id.id]['sold_qty'] = product_sale_report_dict[product.product_id.id]['out_qty'] - product_sale_report_dict[product.product_id.id]['return_qty']
                        product_sale_report_dict[product.product_id.id]['out_amount'] += out_amount
                        product_sale_report_dict[product.product_id.id]['return_amount'] += return_amount
                        product_sale_report_dict[product.product_id.id]['sold_amount'] = product_sale_report_dict[product.product_id.id]['out_amount'] - product_sale_report_dict[product.product_id.id]['return_amount']

                    else:
                        out_qty = product.quantity if inv.type == 'in_invoice' else 0
                        return_qty = product.quantity if inv.type == 'in_refund' else 0

                        out_amount = out_qty * product.price_unit if inv.type == 'in_invoice' else 0
                        return_amount = out_qty * product.price_unit if inv.type == 'in_refund' else 0

                        product_sale_report_dict[product.product_id.id] = {
                            'product_id': product.product_id.id,
                            'product_name': product.product_id.name,
                            'out_qty': out_qty,
                            'return_qty': return_qty,
                            'sold_qty': out_qty - return_qty,
                            'out_amount': out_amount,
                            'return_amount': return_amount,
                            'sold_amount': out_amount - return_amount
                        }

                for payment in inv_obj.search([('ref', '=', inv.name)]):
                    vals = {
                        'order_id': '',
                        'order_name': '',
                        'order_date': '',
                        'customer_name': '',
                        'invoice_no': '',
                        'invoice_date': '',
                        'sales_person': '',
                        'product_name': payment.name,
                        'quantity': '',
                        'unit_price': '',
                        'total_price': '',
                        'debit': '',
                        'credit': payment.amount_total,
                        'balance': ''
                    }

                    customer_invs_list.append(vals)
        # product_sale_report_list
        for key in product_sale_report_dict:
            product_sale_report_list.append(product_sale_report_dict[key])

        product_sale_report_list_sorted = sorted(product_sale_report_list, key=lambda i: i['sold_amount'],
                                                 reverse=True)
        # sales_person_ranking_list
        for key in sales_person_ranking_dict:
            grand_total_sale += sales_person_ranking_dict[key]['total_sale']
        if grand_total_sale!= 0:
            for key in sales_person_ranking_dict:
                sale_percent = (sales_person_ranking_dict[key]['total_sale'] / grand_total_sale) * 100
                sales_person_ranking_dict[key]['percentage'] = round(sale_percent, 2)
                sales_person_ranking_list.append(sales_person_ranking_dict[key])

        sales_person_ranking_list_sorted = sorted(sales_person_ranking_list, key=lambda i: i['total_sale'],
                                                  reverse=True)
        data = {
            'model': 'sale.order',
            'form': self.read()[0],
            'csr': customer_invs_list,
            'total_debit': total_debit,
            'total_credit': total_credit,
            'total_balance': total_balance,
            'from_date': datetime.datetime.strptime(from_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'to_date': datetime.datetime.strptime(to_date, '%Y-%m-%d').strftime('%d-%b-%Y'),
            'pro_sale': product_sale_report_list_sorted,
            'sp_sale': sales_person_ranking_list_sorted
        }
        if excel:
            return data
        else:
            return self.env.ref('custom_purchase_order.detail_vendor_ledger_report_tmpl').with_context(landscape=True).report_action(self, data=data)