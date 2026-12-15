from odoo import fields, models, _
from odoo.exceptions import ValidationError
from datetime import date, datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


def get_years():
    year_list = []
    crn_year = datetime.now().year
    for i in range(2021, crn_year + 10):
        year_list.append((str(i), str(i)))
    return year_list


class InventoryReserveStockReportWizard(models.TransientModel):
    _name = "inventory.reserve.stock.report.wizard"
    _description = "Inventory Reserve Stock Report Wizard"

    file_data = fields.Binary('Inventory Reserve Stock Report')
    start_date = fields.Date(string='Start Date',)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    product_id = fields.Many2one('product.product', string='Product', help="Product",
                                 domain="[('state', '=', 'approve')]")
    location_id = fields.Many2one('stock.location', string='Location',
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")

    def date_constrains(self, start_date, end_date):
        if start_date:
            start_date = start_date
        else:
            start_date = datetime.strptime('2000-01-01', '%Y-%m-%d').date()

        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def inventory_reserve_stock_report_excel(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.inventory_reserve_stock_report_sql(start_date, end_date, product_id, location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Inventory Reserve Stock Report.xlsx"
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

        sheet = workbook.add_worksheet('Inventory Reserve Stock Report')

        sheet.merge_range(0, 0, 1, 4, "Inventory Reserve Stock Report", format0)

        if data['form']['start_date']:
            sheet.merge_range(2, 0, 2, 2, 'From: {0}'.format(start_date), format1)
        else:
            sheet.merge_range(2, 0, 2, 2, 'From: ', format1)
        sheet.merge_range(3, 0, 3, 2, 'To: {0}'.format(end_date), format1)
        sheet.merge_range(2, 3, 2, 4, 'Location: {0}'.format(data['locationName']), format3)
        sheet.merge_range(3, 3, 3, 4, 'Product: {0}'.format(data['productName']), format3)

        sheet.write(4, 0, 'Sl.', format2)
        sheet.write(4, 1, 'Location', format1)
        sheet.write(4, 2, 'Product', format1)
        sheet.write(4, 3, 'Reserve User', format1)
        sheet.write(4, 4, 'Reserve Qty.', format2)

        row = 5
        col = 0
        sl_no = 1

        for line in data['csr']:
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['location'], format4)
            col = col + 1
            sheet.write(row, col, line['product'], format4)
            col = col + 1
            sheet.write(row, col, line['reserve_user'], format4)
            col = col + 1
            sheet.write(row, col, line['reserve_stock'], format5)

            row = row + 1
            col = 0
            sl_no = sl_no + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Inventory Reserve Stock Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=inventory.reserve.stock.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def inventory_reserve_stock_report_pdf(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.inventory_reserve_stock_report_sql(start_date, end_date, product_id, location_id)

        return self.env.ref(
            'custom_sale.inventory_reserve_stock_report_tmpl').with_context(landscape=False).report_action(self, data=data)

    def inventory_reserve_stock_report_sql(self, start_date, end_date, product_id, location_id):
        startDateFilter = ""
        productFilter = ""
        locationFilter = ""
        locationName = "All"
        productName = "All"

        if start_date:
            startDateFilter = "%s" % start_date

        if product_id:
            productFilter = "AND sol.product_id = '{0}'".format(product_id.id)
            productName = product_id.name

        if location_id:
            locationFilter = "AND so.shop_id = {0}".format(location_id.id)
            locationName = location_id.name

        data_sql = """
                    SELECT sl.name AS location, main_tbl.product_id, rp.name AS reserve_user, COALESCE(SUM(main_tbl.reserve_stock), 0) AS reserve_stock
                    FROM (
                        SELECT so.shop_id AS shop_id, sol.product_id AS product_id, so.reserve_stock_user_id AS reserve_user, COALESCE(SUM(sol.order_reserve_stock), 0) AS reserve_stock
                        FROM sale_order AS so
                        JOIN sale_order_line AS sol ON sol.order_id = so.id
                        WHERE sol.order_reserve_stock != 0 AND DATE(so.date_order) BETWEEN '{0}' and '{1}'
                        {2} {3}
                        GROUP BY so.shop_id, sol.product_id, so.reserve_stock_user_id
                    ) main_tbl
                    LEFT JOIN stock_location sl ON sl.id = main_tbl.shop_id
                    LEFT JOIN res_users ru ON ru.id = main_tbl.reserve_user
                    LEFT JOIN res_partner rp ON rp.id = ru.partner_id
                    GROUP BY sl.name, main_tbl.product_id, rp.name
                    ORDER BY sl.name, main_tbl.product_id, rp.name
                    """.format(startDateFilter, end_date, productFilter, locationFilter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data_list = []

        for rec in data_res:
            vals = {
                'location': rec['location'],
                'product': self.env['product.product'].search([('id', '=', rec['product_id'])], limit=1).name,
                'reserve_user': rec['reserve_user'],
                'reserve_stock': rec['reserve_stock']
            }
            data_list.append(vals)

        data_list = sorted(data_list, key=lambda d: (d['location'], d['product']))

        data = {
            'model': 'inventory.reserve.stock.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'start_date': start_date,
            'end_date': end_date,
            'locationName': locationName,
            'productName': productName,
        }

        return data