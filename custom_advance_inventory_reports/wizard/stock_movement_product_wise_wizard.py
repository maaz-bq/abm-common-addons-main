from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO
from datetime import datetime,date


class StockMovementProductWizard(models.TransientModel):
    _name = "stock.movement.product.wizard"
    _description = "Stock Movement Product Summary"

    file_data = fields.Binary('Stock Movement Summary Report')
    start_date = fields.Date('Start Period', required=True)
    end_date = fields.Date('End Period', required=True)
    product_id = fields.Many2one('product.product', string="Products", domain=[('state', '=', 'approve')])
    location_ids = fields.Many2many('stock.location', string='Locations',
                                    domain=[('usage', '=', 'internal'), ('state', '=', 'done')])

    def date_constrains(self, start_date, end_date):
        if start_date:
            start_date = start_date
        else:
            start_date = datetime.datetime.strptime('2000-01-01', '%Y-%m-%d').date()

        if start_date > end_date:
            raise ValidationError(_('Start date cannot be greater than the end date.'))

        return [start_date, end_date]

    def stock_movement_summary_excel(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        product_id = self.product_id
        location_ids = self.location_ids

        file_name = "Product wise Stock Movement Detail Report (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()

        # get data from sql
        data = self.stock_movement_summary_sql(start_date, end_date, product_id, location_ids)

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

        format3 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format3.set_align('left')
        format3.set_border()

        format4 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format4.set_align('right')
        format4.set_border()

        format5 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format5.set_border()

        sheet = workbook.add_worksheet('Product wise Stock Movement Detail Report')
        sheet.merge_range(0, 0, 1, 5, 'Product wise Stock Movement Detail Report ({0} - {1})'.format(start_date, end_date), format0)

        sheet.write(2, 0, 'Date', format1)
        sheet.write(2, 1, 'Operation', format1)
        sheet.write(2, 2, 'Opening Qty	', format2)
        # sheet.write(2, 2, 'Source Location', format1)
        # sheet.write(2, 3, 'Destination Location', format1)
        sheet.write(2, 3, 'Total In', format2)
        sheet.write(2, 4, 'Total Out', format2)
        sheet.write(2, 5, 'Closing Qty', format2)

        total_op = 0
        total_cum_in = 0
        total_cum_out = 0
        total_close = 0

        row = 3
        col = 0

        qty = 0
        for rec in data['csr']:
            print(rec['date'])
            sheet.write(row, col, rec['date'].strftime("%d/%m/%Y"), format3)
            sheet.write(row, col + 1, rec['reference'], format3)
            # sheet.write(row, col + 2, self.env['stock.location'].browse(rec['location_id']).name, format3)
            sheet.write(row, col + 2, rec['opening'], format4)
            sheet.write(row, col + 3, rec['total_in'], format4)
            sheet.write(row, col + 4, rec['total_out'], format4)
            sheet.write(row, col + 5, rec['closing'], format4)
            row = row + 1

        final_row = row
        final_col = 0
        # sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format5)
        # sheet.write(final_row, final_col + 2, '{0:,.3f}'.format(total_op), format5)
        # sheet.write(final_row, final_col + 3, '{0:,.3f}'.format(total_cum_in), format5)
        # sheet.write(final_row, final_col + 4, '{0:,.3f}'.format(total_cum_out), format5)
        # sheet.write(final_row, final_col + 5, '{0:,.3f}'.format(total_close), format5)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Stock Movement Product Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=stock.movement.product.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def stock_movement_summary_pdf(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        product_id = self.product_id

        # get data from sql
        data = self.stock_movement_summary_sql(start_date, end_date, product_id)

        return self.env.ref(
            'custom_advance_inventory_reports.stock_movement_summary_tmpl').with_context(landscape=True).report_action(self, data=data)

    # def stock_movement_summary_sql(self, start_date, end_date,  product_id):
    #     startDateFilter = ""
    #     productFilter = ""
    #
    #     if start_date:
    #         startDateFilter = "%s" % start_date
    #     if product_id:
    #         productFilter = "AND sml.product_id = %s" % product_id.id
    #
    #     data_sql = """ select id, date , qty_done, reference , location_id, location_dest_id from stock_move_line sml where DATE(date) BETWEEN '{0}' AND '{1}' {2}
    #                 """.format(startDateFilter, end_date, productFilter)
    #     self.env.cr.execute(data_sql)
    #     data_list = self.env.cr.dictfetchall()
    #
    #     data = {
    #         'model': 'stock.movement.product.wizard',
    #         'form': self.read()[0],
    #         'csr': data_list,
    #         'start_date': start_date,
    #         'end_date': end_date,
    #     }
    #
    #     return data

    def stock_movement_summary_sql(self, start_date, end_date,  product_id, location_ids):
        startDateFilter = ""
        productFilter = ""
        loc_ids = tuple(self.env['stock.location'].search([('usage', '=', 'internal'), ('state', '=', 'done')]).ids)
        if start_date:
            startDateFilter = "%s" % start_date
        if product_id:
            productFilter = "AND pp.id = %s" % product_id.id
        if len(location_ids) > 1:
            locationFilter1 = "sm.location_dest_id IN {0}".format(location_ids)
            locationFilter2 = "sm.location_id IN {0}".format(location_ids)
        elif len(location_ids) == 1:
            locationFilter1 = "sm.location_dest_id = %s" % location_ids.id
            locationFilter2 = "sm.location_id = %s" % location_ids.id
        else:
            if len(loc_ids) > 1:
                locationFilter1 = "sm.location_dest_id IN {0}".format(loc_ids)
                locationFilter2 = "sm.location_id IN {0}".format(loc_ids)
            elif len(loc_ids) == 1:
                locationFilter1 = "sm.location_dest_id = %s" % loc_ids[0]
                locationFilter2 = "sm.location_id = %s" % loc_ids[0]
            else:
                raise ValidationError(_('No store location is approved.'))
        data_sql = """
                    SELECT categ_id, product_id, SUM(opening) AS opening
                        FROM(
                            SELECT categ_id, product_id, (op_total_in - op_total_out) AS opening, 0 AS total_in, 0 AS total_out
                            FROM(
                                SELECT pt.categ_id, sm.product_id,
                                COALESCE(SUM(CASE
                                    WHEN {1} THEN COALESCE(product_uom_qty, 0) ELSE 0
                                END), 0) AS op_total_in,
                                COALESCE(SUM(CASE
                                    WHEN {2} THEN COALESCE(product_uom_qty, 0) ELSE 0
                                END), 0) AS op_total_out
                                FROM stock_move sm
                                JOIN product_product pp ON pp.id = sm.product_id
                                JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                JOIN stock_location sl ON sl.id = sm.location_id
                                WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                                AND DATE(date) < '{0}'
                                 {3}
                                GROUP BY pt.categ_id, sm.product_id
                                ORDER BY pt.categ_id, sm.product_id
                            ) tbl1
                        ) tbl3
                        GROUP BY tbl3.categ_id, tbl3.product_id
                        ORDER BY tbl3.categ_id, tbl3.product_id
                    """.format(startDateFilter, locationFilter1, locationFilter2, productFilter)
        self.env.cr.execute(data_sql)
        opening_list = self.env.cr.dictfetchall()
        if opening_list:
            opening = opening_list[0]['opening']
        else:
            opening = 0

        data_sql = """
                    select sm.id, sm.date, sm.product_id, pp.product_tmpl_id, sm.reference,
                    COALESCE(CASE
                        WHEN {2} THEN COALESCE(qty_done, 0) ELSE 0
                    END) AS total_in,
                    COALESCE(CASE
                        WHEN {3} THEN COALESCE(qty_done, 0) ELSE 0
                    END) AS total_out,
                    * from stock_move_line sm 
                    JOIN product_product pp ON pp.id = sm.product_id
                    JOIN product_template pt ON pt.id = pp.product_tmpl_id
                    JOIN stock_location sl ON sl.id = sm.location_id
                    where sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                    AND DATE(date) BETWEEN '{0}' AND '{1}' {4}
                    order by sm.id asc
                    """.format(startDateFilter,end_date, locationFilter1, locationFilter2, productFilter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()
        # print(data_list)
        master_list = []
        new_opening = 0
        closing = 0
        for rec in data_list:
            if not new_opening:
                new_opening = opening
                closing = new_opening + (rec['total_in'] - rec['total_out'])
            else:
                new_opening = closing
                closing = new_opening + (rec['total_in'] - rec['total_out'])

            vals = {
                'categ_name': self.env['product.category'].browse(rec['categ_id']).name,
                'product_name': self.env['product.product'].browse(rec['product_id']).display_name,
                'opening': new_opening,
                'closing': closing,
                'total_in': rec['total_in'],
                'date': rec['date'],
                'total_out': rec['total_out'],
                'reference': rec['reference'],
            }
            new_opening = closing
            master_list.append(vals)

        data = {
            'model': 'stock.movement.summary.wizard',
            'form': self.read()[0],
            'csr': master_list,
            'start_date': start_date,
            'end_date': end_date,
        }

        return data