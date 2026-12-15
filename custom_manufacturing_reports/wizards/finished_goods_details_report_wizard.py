from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
import copy

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class FinishedGoodsDetailsReportWizard(models.TransientModel):
    _name = "finished.goods.details.report.wizard"
    _description = "Finished Goods Details Report"

    file_data = fields.Binary('Finished Goods Details Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    location_id = fields.Many2one('stock.location', string='Location', required=True,
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")

    def get_product_domain(self):
        prod_ids = []
        prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
        if prod_std_obj:
            prod_ids = prod_std_obj.mapped('product_id').ids
        return [('state', '=', 'approve'),('product_group', '=', 'product'), ('id', 'in', prod_ids)]

    product_id = fields.Many2one('product.product', string='Finished Goods', domain=get_product_domain)

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def finished_goods_details_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        # get data from sql
        data = self.finished_goods_details_report_sql(start_date, end_date, product_id, location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Finished Goods Details Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Finished Goods Details Report (%s - %s)' % (start_date, end_date))

        head_row = 2
        head_col = 0
        head_col2 = 0

        sheet.write(head_row, head_col, 'Description', format1)
        head_col = head_col + 1
        sheet.write(head_row, head_col, 'Opening Balance (Pcs)', format3)
        head_col = head_col + 1

        sheet.write(head_row, head_col, None, format1)
        head_col2 = head_col2 + 1

        for rec in range(len(data['date_list'])):
            sheet.write(head_row, head_col, 'Finished Goods Produced (Pcs)', format3)
            head_col = head_col + 1
            sheet.write(head_row, head_col, 'Finished Goods Sales (Pcs)', format3)
            head_col = head_col + 1
            sheet.write(head_row, head_col, 'Balance (Pcs)', format3)
            head_col = head_col + 1

            if rec == 0:
                sheet.merge_range(head_row + 1, head_col2, head_row + 1, head_col2 + 3,
                                  datetime.strptime(str(data['date_list'][rec]), '%Y-%m-%d').strftime('%d-%b-%Y'),
                                  format2)
                head_col2 = head_col2 + 4
            else:
                sheet.merge_range(head_row + 1, head_col2, head_row + 1, head_col2 + 2,
                                  datetime.strptime(str(data['date_list'][rec]), '%Y-%m-%d').strftime('%d-%b-%Y'),
                                  format2)
                head_col2 = head_col2 + 3

        sheet.merge_range(0, 0, 0, (head_col2 - 1), "Finished Goods Details Report ({0})".format(data['location_name']),
                          format0)
        sheet.merge_range(1, 0, 1, (head_col2 - 1), "{0} to {1}".format(start_date, end_date), format0)

        row = 4
        col = 0

        balance = 0
        total_balance = 0

        for i in data['csr']:
            sheet.write(row, col, i['product_name'], format4)
            col = col + 1
            for j in data['op_data_list']:
                if j['product_id'] == i['product_id']:
                    sheet.write(row, col, round(j['opening'], 2), format6)
                    balance = balance + j['opening']
                    col = col + 1
                    break
            else:
                sheet.write(row, col, 0, format6)
                balance = balance + 0
                col = col + 1

            date_qty_dict = i['date_qty_list'][0]

            for k in date_qty_dict:
                sheet.write(row, col, round(date_qty_dict[k]['total_in'], 2), format6)
                balance = balance + date_qty_dict[k]['total_in']
                col = col + 1

                sheet.write(row, col, round(date_qty_dict[k]['total_out'], 2), format6)
                balance = balance + date_qty_dict[k]['total_out']
                col = col + 1

                sheet.write(row, col, round(balance, 2), format6)
                col = col + 1

            row = row + 1
            col = 0
            balance = 0

        final_row = row
        final_col = 0

        sheet.write(final_row, final_col, 'Total Received & Issues', format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(sum([op['opening'] for op in data['op_data_list']]), 2), format7)
        total_balance = total_balance + sum([op['opening'] for op in data['op_data_list']])
        final_col = final_col + 1
        date_qty_dict = data['fg_total_qty'][0]['date_qty_list'][0]
        for rec in date_qty_dict:
            sheet.write(final_row, final_col, round(date_qty_dict[rec]['total_in'], 2), format7)
            final_col = final_col + 1
            sheet.write(final_row, final_col, round(date_qty_dict[rec]['total_out'], 2), format7)
            final_col = final_col + 1
            total_balance = total_balance + (date_qty_dict[rec]['total_in'] - date_qty_dict[rec]['total_out'])
            sheet.write(final_row, final_col, round(total_balance, 2), format7)
            final_col = final_col + 1

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Finished Goods Details Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=finished.goods.details.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def finished_goods_details_report_sql(self, start_date, end_date, product_id, location_id):
        delta = (end_date - start_date).days + 1

        if delta > 31:
            raise ValidationError('Unable to process due to date range is more than 31 days.')

        date_list = [(start_date + timedelta(days=i)) for i in range(delta)]

        date_qty_list = [{
            str(rec).replace('-', ''): {
                'total_in': 0.00,
                'total_out': 0.00,
            }
            for rec in date_list
        }]

        prod_ids = []
        prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
        if prod_std_obj:
            prod_ids = prod_std_obj.mapped('product_id').ids

        productFilter = ""
        if product_id:
            productFilter = "AND sm.product_id = %s" % product_id.id
        else:
            if len(prod_ids) > 1:
                productFilter = "AND sm.product_id in {0}".format(tuple(prod_ids))
            elif len(prod_ids) == 1:
                productFilter = "AND sm.product_id = %s" % prod_ids[0]

        data_sql = """
                    SELECT day_tbl.date, product_id, COALESCE(SUM(total_in), 0) AS total_in, COALESCE(SUM(total_out), 0) AS total_out
                    FROM (
                        SELECT DATE(days) AS date
                        FROM generate_series('{0}'::DATE, '{1}'::DATE, '1 day') days
                    ) day_tbl
                    LEFT JOIN (
                        SELECT date, product_id, total_in, total_out
                        FROM(
                            SELECT DATE(sm.date) AS date, sm.product_id,
                            COALESCE(SUM(CASE
                                WHEN sm.location_dest_id = {3} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS total_in,
                            COALESCE(SUM(CASE
                                WHEN sm.location_id = {3} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS total_out
                            FROM stock_move sm
                            JOIN product_product pp ON pp.id = sm.product_id
                            JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            JOIN stock_location sl ON sl.id = sm.location_id
                            WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                            AND DATE(date) BETWEEN '{0}' AND '{1}' {2}
                            AND (sm.location_dest_id = {3} OR sm.location_id = {3})
                            GROUP BY sm.date, sm.product_id
                            ORDER BY sm.date, sm.product_id
                        ) tbl1
                    ) mtbl ON mtbl.date = day_tbl.date
                    GROUP BY day_tbl.date, mtbl.product_id
                    ORDER BY day_tbl.date, mtbl.product_id
                    """.format(start_date, end_date, productFilter, location_id.id)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data_list = []
        product_list = []

        for rec in data_res:
            if rec['product_id'] is not None:
                product_list = []
                vals = {
                    'product_name': self.env['product.product'].browse(rec['product_id']).name,
                    'product_id': rec['product_id'],
                    'date_qty_list': copy.deepcopy(date_qty_list)
                }
                data_list.append(vals)
                product_list.append(rec['product_id'])
                print(product_list)

        if len(product_list) > 1:
            productFilter = "AND sm.product_id in {0}".format(tuple(product_list))
        elif len(product_list) == 1:
            productFilter = "AND sm.product_id = {0}".format(product_list[0])

        op_data_sql = """
                        SELECT op_tbl.product_id, COALESCE(SUM(op_total_in - op_total_out), 0) AS opening
                        FROM(
                            SELECT DATE(sm.date) AS date, sm.product_id,
                            COALESCE(SUM(CASE
                                WHEN sm.location_dest_id = {2} THEN COALESCE(sm.product_uom_qty, 0) ELSE 0
                            END), 0) AS op_total_in,
                            COALESCE(SUM(CASE
                                WHEN sm.location_id = {2} THEN COALESCE(sm.product_uom_qty, 0) ELSE 0
                            END), 0) AS op_total_out
                            FROM stock_move sm
                            JOIN product_product pp ON pp.id = sm.product_id
                            JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            JOIN stock_location sl ON sl.id = sm.location_id
                            WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                            AND DATE(sm.date) < '{0}' {1} AND (sm.location_dest_id = {2} OR sm.location_id = {2})
                            GROUP BY sm.date, sm.product_id
                            ORDER BY sm.date, sm.product_id
                        ) op_tbl
                        GROUP BY op_tbl.product_id
                        ORDER BY op_tbl.product_id;
                        """.format(start_date, productFilter, location_id.id)
        self.env.cr.execute(op_data_sql)
        op_data_list = self.env.cr.dictfetchall()

        fg_total_qty = [{'date_qty_list': copy.deepcopy(date_qty_list)}]

        for i in data_list:
            prod_id = i['product_id']
            date_qty_list = i['date_qty_list']
            date_qty_dict = date_qty_list[0]
            fg_total_qty_dict = fg_total_qty[0]['date_qty_list'][0]

            for j in data_res:
                sql_prod_id = j['product_id']
                date = j['date']

                if prod_id == sql_prod_id:
                    for k in date_qty_dict:
                        if k == str(date).replace('-', ''):
                            date_qty_dict[k]['total_in'] = j['total_in']
                            date_qty_dict[k]['total_out'] = j['total_out']
                            break
                    for l in fg_total_qty_dict:
                        if l == str(date).replace('-', ''):
                            fg_total_qty_dict[l]['total_in'] += j['total_in']
                            fg_total_qty_dict[l]['total_out'] += j['total_out']
                            break
        print(data_res)
        print("data_list",data_list)
        print("op_data_list",op_data_list)
        print("data_list",data_list)
        print("fg_total_qty",fg_total_qty)
        data = {
            'model': 'finished.goods.details.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'op_data_list': op_data_list,
            'date_list': date_list,
            'fg_total_qty': fg_total_qty,
            'location_name': self.location_id.name,
        }

        return data
