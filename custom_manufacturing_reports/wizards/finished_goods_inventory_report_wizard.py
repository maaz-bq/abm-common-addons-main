from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from datetime import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class FinishedGoodsInventoryReportWizard(models.TransientModel):
    _name = "finished.goods.report.wizard"
    _description = "Finished Goods Summary Report"

    file_data = fields.Binary('Finished Goods Summary Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    location_id = fields.Many2one('stock.location', string='Location', required=True,
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")
    report_type = fields.Selection([
        ('01', 'Details'),
        ('02', 'Summary'),
    ], string='Report Type', required=True, default='01')

    def get_product_domain(self):
        prod_ids = []
        prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
        if prod_std_obj:
            prod_ids = prod_std_obj.mapped('product_id').ids
        return [('state', '=', 'approve'), ('id', 'in', prod_ids)]

    product_id = fields.Many2one('product.product', string='Finished Goods', domain=get_product_domain)

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def finished_goods_inventory_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id
        report_type = self.report_type

        # get data from sql
        data = self.finished_goods_inventory_report_sql(start_date, end_date, product_id, location_id, report_type)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Finished Goods Summary Report (%s - %s).xlsx" % (start_date, end_date)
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

        if report_type == '01':
            sheet = workbook.add_worksheet('Finished Goods Summary Report (%s - %s)' % (start_date, end_date))

            sheet.merge_range(0, 0, 0, 6, "Finished Goods ({0})".format(data['location_name']), format0)
            sheet.merge_range(1, 0, 1, 6, "{0} to {1}".format(start_date, end_date), format0)

            sheet.write(2, 0, 'Sl. No.', format2)
            sheet.write(2, 1, 'Date', format1)
            sheet.write(2, 2, 'Description', format1)
            sheet.write(2, 3, 'Opening Balance({0})'.format(data['product_uom']), format2)
            sheet.write(2, 4, 'Received Quantity({0})'.format(data['product_uom']), format1)
            sheet.write(2, 5, 'Issue Quantity({0})'.format(data['product_uom']), format2)
            sheet.write(2, 6, 'Balance({0})'.format(data['product_uom']), format2)

            row = 3
            col = 0
            sl_no = 1
            op_qty = data['op_data_list'][0]['opening']
            total_receive_qty = 0
            total_issue_qty = 0
            total_balance_qty = 0

            for line in data['csr']:
                sheet.write(row, col, sl_no, format5)
                col = col + 1
                sheet.write(row, col, datetime.strptime(str(line['date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format4)
                col = col + 1
                sheet.write(row, col, data['form']['product_id'][1], format4)
                col = col + 1
                sheet.write(row, col, '{0:,.2f}'.format(round(op_qty, 2)), format6)
                col = col + 1
                sheet.write(row, col, '{0:,.2f}'.format(round(line['total_in'], 2)), format6)
                total_receive_qty = total_receive_qty + line['total_in']
                col = col + 1
                sheet.write(row, col, '{0:,.2f}'.format(round(line['total_out'], 2)), format6)
                total_issue_qty = total_issue_qty + line['total_out']
                col = col + 1
                balance_qty = op_qty + (line['total_in'] - line['total_out'])
                sheet.write(row, col, '{0:,.2f}'.format(round(balance_qty, 2)), format6)
                total_balance_qty = total_balance_qty + balance_qty

                row = row + 1
                col = 0
                sl_no = sl_no + 1
                op_qty = balance_qty

            final_row = row
            final_col = 0

            sheet.merge_range(final_row, final_col, final_row, final_col + 3, 'TOTAL', format7)
            final_col = final_col + 4
            sheet.write(final_row, final_col, '{0:,.2f}'.format(round(total_receive_qty, 2)), format7)
            final_col = final_col + 1
            sheet.write(final_row, final_col, '{0:,.2f}'.format(round(total_issue_qty, 2)), format7)
            final_col = final_col + 1
            sheet.write(final_row, final_col, '{0:,.2f}'.format(round(total_balance_qty, 2)), format7)
        else:
            sheet = workbook.add_worksheet('Finished Goods Summary Report (%s - %s)' % (start_date, end_date))

            sheet.merge_range(0, 0, 0, 5, "Finished Goods ({0})".format(data['location_name']), format0)
            sheet.merge_range(1, 0, 1, 5, "{0} to {1}".format(start_date, end_date), format0)

            sheet.write(2, 0, 'Sl. No.', format2)
            sheet.write(2, 1, 'Description', format1)
            sheet.write(2, 2, 'Opening Balance', format2)
            sheet.write(2, 3, 'Received Quantity', format1)
            sheet.write(2, 4, 'Issue Quantity', format2)
            sheet.write(2, 5, 'Balance', format2)

            row = 3
            col = 0
            sl_no = 1
            total_opening_qty = 0
            total_receive_qty = 0
            total_issue_qty = 0
            total_balance_qty = 0

            for line in data['csr']:
                sheet.write(row, col, sl_no, format5)
                col = col + 1
                sheet.write(row, col, line['product_name'], format4)
                col = col + 1
                sheet.write(row, col, '{0:,.2f}'.format(round(line['opening'], 2)), format6)
                total_opening_qty = total_opening_qty + line['opening']
                col = col + 1
                sheet.write(row, col, '{0:,.2f}'.format(round(line['total_in'], 2)), format6)
                total_receive_qty = total_receive_qty + line['total_in']
                col = col + 1
                sheet.write(row, col, '{0:,.2f}'.format(round(line['total_out'], 2)), format6)
                total_issue_qty = total_issue_qty + line['total_out']
                col = col + 1
                balance_qty = line['opening'] + (line['total_in'] - line['total_out'])
                sheet.write(row, col, '{0:,.2f}'.format(round(balance_qty, 2)), format6)
                total_balance_qty = total_balance_qty + balance_qty

                row = row + 1
                col = 0
                sl_no = sl_no + 1

            final_row = row
            final_col = 0

            sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'TOTAL', format7)
            final_col = final_col + 2
            sheet.write(final_row, final_col, '{0:,.2f}'.format(round(total_opening_qty, 2)), format7)
            final_col = final_col + 1
            sheet.write(final_row, final_col, '{0:,.2f}'.format(round(total_receive_qty, 2)), format7)
            final_col = final_col + 1
            sheet.write(final_row, final_col, '{0:,.2f}'.format(round(total_issue_qty, 2)), format7)
            final_col = final_col + 1
            sheet.write(final_row, final_col, None, format7)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Finished Goods Summary Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=finished.goods.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def finished_goods_inventory_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id
        report_type = self.report_type

        # get data from sql
        data = self.finished_goods_inventory_report_sql(start_date, end_date, product_id, location_id, report_type)

        return self.env.ref(
            'custom_manufacturing_reports.finished_goods_inventory_report_tmpl').with_context(landscape=False).report_action(self, data=data)

    def finished_goods_inventory_report_sql(self, start_date, end_date, product_id, location_id, report_type):
        delta = (end_date - start_date).days + 1

        if report_type == '01':
            if delta > 31:
                raise ValidationError('Unable to process due to date range is more than 31 days.')
        else:
            if delta > 365:
                raise ValidationError('Unable to process due to date range is more than 365 days.')

        op_data_list = []
        productFilter = ""
        product_uom = ""

        prod_ids = []
        prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
        if prod_std_obj:
            prod_ids = prod_std_obj.mapped('product_id').ids

        if product_id:
            productFilter = "AND sm.product_id = %s" % product_id.id
            product_uom = product_id.uom_id.name
        else:
            if len(prod_ids) > 1:
                productFilter = "AND sm.product_id in {0}".format(tuple(prod_ids))
            elif len(prod_ids) == 1:
                productFilter = "AND sm.product_id = %s" % prod_ids[0]
                product_uom = self.env['product.product'].browse(prod_ids[0]).uom_id.name

        if report_type == '01':
            op_data_sql = """
                        SELECT COALESCE(SUM(op_total_in - op_total_out), 0) AS opening
                        FROM(
                            SELECT sm.product_id,
                            COALESCE(SUM(CASE
                                WHEN sm.location_dest_id = 8 THEN COALESCE(sm.product_uom_qty, 0) ELSE 0
                            END), 0) AS op_total_in,
                            COALESCE(SUM(CASE
                                WHEN sm.location_id = 8 THEN COALESCE(sm.product_uom_qty, 0) ELSE 0
                            END), 0) AS op_total_out
                            FROM stock_move sm
                            JOIN product_product pp ON pp.id = sm.product_id
                            JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            JOIN stock_location sl ON sl.id = sm.location_id
                            WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                            AND DATE(sm.date) < '{0}' {1} AND (sm.location_dest_id = {2} OR sm.location_id = {2})
                            GROUP BY sm.date, sm.product_id
                            ORDER BY sm.date, sm.product_id
                        ) op_tbl;
                        """.format(start_date, productFilter, location_id.id)
            self.env.cr.execute(op_data_sql)
            op_data_list = self.env.cr.dictfetchall()

            data_sql = """
                        SELECT day_tbl.date, COALESCE(SUM(total_in), 0) AS total_in, COALESCE(SUM(total_out), 0) AS total_out
                        FROM (
                            SELECT DATE(days) AS date
                            FROM generate_series('{0}'::DATE, '{1}'::DATE, '1 day') days
                        ) day_tbl
                        LEFT JOIN (
                            SELECT date, total_in, total_out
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
                                AND DATE(date) BETWEEN '{0}' AND '{1}' {2} AND (sm.location_dest_id = {3} OR sm.location_id = {3})
                                GROUP BY sm.date, sm.product_id
                                ORDER BY sm.date, sm.product_id
                            ) tbl1
                        ) mtbl ON mtbl.date = day_tbl.date
                        GROUP BY day_tbl.date
                        ORDER BY day_tbl.date
                        """.format(start_date, end_date, productFilter, location_id.id)
            self.env.cr.execute(data_sql)
            data_list = self.env.cr.dictfetchall()
        else:
            data_sql = """
                        SELECT product_id, COALESCE(SUM(opening), 0) AS opening, COALESCE(SUM(total_in), 0) AS total_in, COALESCE(SUM(total_out), 0) AS total_out
                        FROM (
                            (SELECT product_id, COALESCE(SUM(op_total_in - op_total_out), 0) AS opening, 0 AS total_in, 0 AS total_out
                            FROM(
                                SELECT sm.product_id,
                                COALESCE(SUM(CASE
                                    WHEN sm.location_dest_id = {3} THEN COALESCE(sm.product_uom_qty, 0) ELSE 0
                                END), 0) AS op_total_in,
                                COALESCE(SUM(CASE
                                    WHEN sm.location_id = {3} THEN COALESCE(sm.product_uom_qty, 0) ELSE 0
                                END), 0) AS op_total_out
                                FROM stock_move sm
                                JOIN product_product pp ON pp.id = sm.product_id
                                JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                JOIN stock_location sl ON sl.id = sm.location_id
                                WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                                AND DATE(sm.date) < '{0}' {2} AND (sm.location_dest_id = {3} OR sm.location_id = {3})
                                GROUP BY sm.product_id
                                ORDER BY sm.product_id
                            ) tbl1
                            GROUP BY tbl1.product_id
                            ORDER BY tbl1.product_id)
                            UNION ALL
                            (SELECT product_id, 0 AS opening, COALESCE(SUM(total_in), 0) AS total_in, COALESCE(SUM(total_out), 0) AS total_out
                            FROM(
                                SELECT sm.product_id,
                                COALESCE(SUM(CASE
                                    WHEN sm.location_dest_id = 8 THEN COALESCE(product_uom_qty, 0) ELSE 0
                                END), 0) AS total_in,
                                COALESCE(SUM(CASE
                                    WHEN sm.location_id = 8 THEN COALESCE(product_uom_qty, 0) ELSE 0
                                END), 0) AS total_out
                                FROM stock_move sm
                                JOIN product_product pp ON pp.id = sm.product_id
                                JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                JOIN stock_location sl ON sl.id = sm.location_id
                                WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                                AND DATE(date) BETWEEN '{0}' AND '{1}' {2} AND (sm.location_dest_id = {3} OR sm.location_id = {3})
                                GROUP BY sm.product_id
                                ORDER BY sm.product_id	
                            ) tbl2
                            GROUP BY tbl2.product_id
                            ORDER BY tbl2.product_id)
                        ) mtbl
                        GROUP BY mtbl.product_id
                        ORDER BY mtbl.product_id
                        """.format(start_date, end_date, productFilter, location_id.id)
            self.env.cr.execute(data_sql)
            data_res = self.env.cr.dictfetchall()

            data_list = []

            for rec in data_res:
                vals = {
                    'product_name': self.env['product.product'].browse(rec['product_id']).name,
                    'product_id': rec['product_id'],
                    'opening': rec['opening'],
                    'total_in': rec['total_in'],
                    'total_out': rec['total_out'],
                }
                data_list.append(vals)

        data = {
            'model': 'finished.goods.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'op_data_list': op_data_list,
            'location_name': self.location_id.name,
            'product_uom': product_uom
        }

        return data
