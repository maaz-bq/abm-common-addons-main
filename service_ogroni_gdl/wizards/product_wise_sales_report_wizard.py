from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class ProductWiseSalesReportWizard(models.TransientModel):
    _name = "product.wise.sales.report.wizard"
    _description = "Product Wise Sales Report Wizard"

    file_data = fields.Binary('Product wise Customer Sales Report')
    start_date = fields.Date(string='From Date', required=True)
    end_date = fields.Date(string='To Date',  required=True, default=fields.Date.context_today)
    partner_id = fields.Many2one('res.partner', string='Customer', domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")
    category_id = fields.Many2one('product.category', string='Product Category')
    product_id = fields.Many2one('product.product', string='Product', help="Main Product",
                                 domain="[('sale_ok', '=', True), ('state', '=', 'approve'), ('product_tmpl_id.categ_id', 'child_of', category_id)]")
    salesman_id = fields.Many2one('res.users', string='Salesperson')

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('End date cannot be greater than the start date.'))

    def product_wise_sales_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id.id
        category_id = self.category_id.id
        product_id = self.product_id.id
        salesman_id = self.salesman_id.id

        # get data from sql
        data = self.product_wise_sales_report_sql(start_date, end_date, partner_id, category_id, product_id, salesman_id)

        start_date = datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Product wise Customer Sales Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Product wise Sales Report')

        sheet.merge_range(0, 0, 1, 7, 'Product wise Customer Sales Report ({0} - {1})'.format(start_date, end_date), format0)

        if data['categ_name']:
            sheet.merge_range(2, 0, 2, 4, 'Categories: {0}'.format(data['categ_name']), format2)
            sheet.merge_range(2, 5, 2, 7, '', format2)
        else:
            sheet.merge_range(2, 0, 2, 4, 'Categories: All Categories', format2)
            sheet.merge_range(2, 5, 2, 7, '', format2)

        old_partner_name = ""
        invoice_name = ""

        sheet.write(3, 0, 'Customer', format1)
        sheet.write(3, 1, 'Date', format3)
        sheet.write(3, 2, 'Invoice', format3)
        sheet.write(3, 3, 'Salesperson', format3)
        sheet.write(3, 4, 'Description', format3)
        sheet.write(3, 5, 'Qty', format3)
        sheet.write(3, 6, 'Unit Price', format2)
        sheet.write(3, 7, 'Total Price', format2)

        t_qty = 0
        t_unit_price = 0
        t_total_price = 0

        row = 4
        col = 0

        for rec in data['csr']:
            if old_partner_name != rec['customer_name']:
                sheet.write(row, col, rec['customer_name'], format4)
                sheet.write(row, col + 1, None, format6)
                sheet.write(row, col + 2, None, format6)
                sheet.write(row, col + 3, None, format6)
                sheet.write(row, col + 4, None, format6)
                sheet.write(row, col + 5, None, format6)
                sheet.write(row, col + 6, None, format6)
                sheet.write(row, col + 7, None, format6)
                row = row + 1

            if invoice_name != rec['invoice_name']:
                sheet.write(row, col, None, format4)
                sheet.write(row, col + 1, rec['invoice_date'], format6)
                sheet.write(row, col + 2, rec['invoice_name'], format6)
                sheet.write(row, col + 3, rec['salesperson'], format6)
                sheet.write(row, col + 4, rec['product_name'], format4)
                sheet.write(row, col + 5, None, format6)
                sheet.write(row, col + 6, None, format6)
                sheet.write(row, col + 7, None, format6)
                row = row + 1

            if invoice_name != rec['invoice_name'] or invoice_name == rec['invoice_name']:
                sheet.write(row, col, None, format4)
                sheet.write(row, col + 1, None, format6)
                sheet.write(row, col + 2, None, format6)
                sheet.write(row, col + 3, None, format6)
                sheet.write(row, col + 4, rec['product_name'], format4)
                if rec['uom']:
                    sheet.write(row, col + 5, str(rec['quantity']) + " " + str(rec['uom']), format6)
                else:
                    sheet.write(row, col + 5, str(rec['quantity']), format6)
                t_qty = t_qty + rec['quantity']
                sheet.write(row, col + 6, rec['price_unit'], format5)
                t_unit_price = t_unit_price + rec['price_unit']
                sheet.write(row, col + 7, rec['total_price'], format5)
                t_total_price = t_total_price + rec['total_price']
                row = row + 1

            old_partner_name = rec['customer_name']
            invoice_name = rec['invoice_name']

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 4, 'Total', format7)
        sheet.write(final_row, final_col + 5, '{0:,.2f}'.format(t_qty), format7)
        sheet.write(final_row, final_col + 6, '{0:,.2f}'.format(t_unit_price), format7)
        sheet.write(final_row, final_col + 7, '{0:,.2f}'.format(t_total_price), format7)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Product wise Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=product.wise.sales.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def product_wise_sales_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        partner_id = self.partner_id.id
        category_id = self.category_id.id
        product_id = self.product_id.id
        salesman_id = self.salesman_id.id

        # get data from sql
        data = self.product_wise_sales_report_sql(start_date, end_date, partner_id, category_id, product_id, salesman_id)

        return self.env.ref(
            'service_ogroni_gdl.product_wise_sales_report_tmpl').with_context(landscape=True).report_action(self,
                                                                                                         data=data)

    def product_wise_sales_report_sql(self, start_date, end_date, partner_id, category_id, product_id, salesman_id):
        product_domain = [('sale_ok', '=', True), ('state', '=', 'approve')]

        if category_id and not product_id:
            product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id)]

        if category_id and product_id:
            product_domain += [('product_tmpl_id.categ_id', 'child_of', category_id), ('id', '=', product_id)]

        product_ids = tuple(self.env['product.product'].search(product_domain).ids)

        categ_name = ''

        if category_id:
            categ_name = self.category_id.name

        partnerFilter = ""
        salesmanFilter = ""
        productFilter = ""

        if partner_id:
            partnerFilter = "AND amv.partner_id = %s" % partner_id
        if salesman_id:
            salesmanFilter = "AND amv.invoice_user_id = '%s'" % salesman_id
        if len(product_ids) > 1:
            productFilter = "AND amvl.product_id IN {0}".format(product_ids)
        else:
            if len(product_ids) > 1:
                productFilter = "AND amvl.product_id IN {0}".format(product_ids)
            elif len(product_ids) == 1:
                productFilter = "AND amvl.product_id = {0}".format(product_ids[0])
            else:
                raise ValidationError(_('No product(s) available.'))

        sql = """
                SELECT amv.partner_id, amv.invoice_partner_display_name as customer_name, DATE(amv.invoice_date) as invoice_date, 
                amv.name as invoice_name, amv.invoice_user_id, amvl.name as product_name, amvl.quantity, amvl.product_uom_id as unit, 
                amvl.price_unit, (amvl.quantity * amvl.price_unit) as total_price
                FROM account_move amv
                JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                WHERE amv.state='posted'
                AND amv.type in ('out_invoice', 'out_refund')
                AND DATE(amv.invoice_date) >= '{0}'
                AND DATE(amv.invoice_date) <= '{1}'
                AND (amv.invoice_for IS NULL OR amv.invoice_for='schedule')
                {2} {3} {4}
                AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                GROUP BY amv.partner_id, amv.invoice_partner_display_name,  amv.invoice_user_id, DATE(amv.invoice_date), amv.type, amv.name, amvl.name, amvl.quantity, amvl.product_uom_id, amvl.price_unit
                ORDER BY amv.invoice_partner_display_name, DATE(amv.invoice_date), amv.type
                   """.format(start_date, end_date, partnerFilter, salesmanFilter, productFilter)

        self.env.cr.execute(sql)
        records = self.env.cr.dictfetchall()

        customer_inv_list = []

        for rec in records:
            vals = {
                'partner_id': rec['partner_id'],
                'customer_name': rec['customer_name'],
                'invoice_date': datetime.datetime.strptime(str(rec['invoice_date']), '%Y-%m-%d').strftime('%d-%b-%Y'),
                'invoice_name': rec['invoice_name'],
                'salesperson': self.env['res.users'].browse(rec['invoice_user_id']).name,
                'product_name': rec['product_name'],
                'quantity': rec['quantity'],
                'uom': self.env['uom.uom'].browse(rec['unit']).name,
                'price_unit': rec['price_unit'],
                'total_price': rec['total_price'],
            }
            customer_inv_list.append(vals)

        data = {
            'model': "product.wise.service.report.wizard",
            'form': self.read()[0],
            'csr': customer_inv_list,
            'start_date': datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            'end_date': datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            'categ_name': categ_name
        }
        return data
