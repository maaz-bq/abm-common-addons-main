from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from datetime import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class ProductionVarianceReportWizard(models.TransientModel):
    _name = "production.variance.report.wizard"
    _description = "Production Variance Report"

    file_data = fields.Binary('Production Variance Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    product_id = fields.Many2one('product.product', string='Product',
                                 domain="[('state', '=', 'approve')]")
    location_id = fields.Many2one('stock.location', string='Location', required=True,
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def production_variance_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.production_variance_report_sql(start_date, end_date, product_id, location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Production Variance Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Production Variance Report (%s - %s)' % (start_date, end_date))

        sheet.merge_range(0, 0, 0, 12, 'Production Variance Report', format0)
        sheet.merge_range(1, 0, 1, 12, "{0} to {1}".format(start_date, end_date), format0)

        sheet.merge_range(3, 0, 3, 3, 'Standard Rate of Raw Material Uses', format8)
        sheet.merge_range(4, 0, 4, 3, '130 Gm = 1 Pc', format4)
        sheet.merge_range(5, 0, 5, 3, '1 Kg or 1000 Gm 7.7 Pcs', format4)
        sheet.merge_range(6, 0, 6, 3, '(130/1000)', format4)

        sheet.write(9, 0, 'SL. No.', format2)
        sheet.write(9, 1, 'Date', format1)
        sheet.write(9, 2, 'Description', format1)
        sheet.merge_range(9, 3, 10, 3, 'Issued RM(KG)', format2)
        sheet.merge_range(9, 4, 9, 5, 'Standard Production (Pcs) Finished Goods', format2)
        sheet.merge_range(9, 6, 9, 7, 'Actual Production (Pcs) Finished Goods', format2)
        sheet.merge_range(9, 8, 9, 9, 'Variance/Shortfall', format2)
        sheet.write(9, 10, 'Production', format2)
        sheet.write(9, 11, 'Wastage', format2)
        sheet.merge_range(9, 12, 10, 12, 'Actual Production Datewise (per Kg)', format2)

        sheet.write(10, 4, 'Quantity', format2)
        sheet.write(10, 5, 'KG', format2)
        sheet.write(10, 6, 'Quantity', format2)
        sheet.write(10, 7, 'KG', format2)
        sheet.write(10, 8, 'Quantity', format2)
        sheet.write(10, 9, 'KG', format2)
        sheet.write(10, 10, '%', format2)
        sheet.write(10, 11, '%', format2)

        total_issue_rm_qty = 0
        total_stndard_prod_qty = 0
        total_stndard_prod_kg = 0
        total_act_prod_qty = 0
        total_act_prod_kg = 0
        total_variance_qty = 0
        total_variance_kg = 0
        row = 11
        col = 0
        sl_no = 1

        for line in data['csr']:
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, datetime.strptime(str(line['date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format4)
            col = col + 1
            sheet.write(row, col, line['product_name'], format4)
            col = col + 1
            # Issued RM(KG)
            sheet.write(row, col, round(line['issue_qty'], 2), format6)
            total_issue_rm_qty = total_issue_rm_qty + round(line['issue_qty'], 2)
            col = col + 1
            # Standard Production (Pcs) Finished Goods
            # Quantity
            stndard_prod_qty = line['issue_qty'] * 7.7
            sheet.write(row, col, round(stndard_prod_qty, 2), format6)
            total_stndard_prod_qty = total_stndard_prod_qty + round(stndard_prod_qty, 2)
            col = col + 1
            # Standard Production (Pcs) Finished Goods
            # KG
            sheet.write(row, col, round(line['issue_qty'], 2), format6)
            total_stndard_prod_kg = total_stndard_prod_kg + round(line['issue_qty'], 2)
            col = col + 1
            # Actual Production (Pcs) Finished Goods
            # Quantity
            sheet.write(row, col, round(line['production_qty'], 2), format6)
            total_act_prod_qty = total_act_prod_qty + round(line['production_qty'], 2)
            col = col + 1
            # Actual Production (Pcs) Finished Goods
            # KG
            act_prod_kg = line['production_qty'] / 7.7
            sheet.write(row, col, round(act_prod_kg, 2), format6)
            total_act_prod_kg = total_act_prod_kg + round(act_prod_kg, 2)
            col = col + 1
            # Variance / Shortfall
            # Quantity
            variance_qty = (line['issue_qty'] * 7.7) - line['production_qty']
            sheet.write(row, col, round(variance_qty, 2), format6)
            total_variance_qty = total_variance_qty + round(variance_qty, 2)
            col = col + 1
            # Variance / Shortfall
            # KG
            variance_kg = line['issue_qty'] - (line['production_qty'] / 7.7)
            sheet.write(row, col, round(variance_kg, 2), format6)
            total_variance_kg = total_variance_kg + round(variance_kg, 2)
            col = col + 1
            # Production(%)
            prod_percentage = (line['production_qty'] / (stndard_prod_qty if stndard_prod_qty != 0 else 1)) * 100
            sheet.write(row, col, '{0:,.2f}%'.format(prod_percentage), format6)
            col = col + 1
            # Wastage(%)
            wastage_percentage = 100 - prod_percentage
            sheet.write(row, col, '{0:,.2f}%'.format(wastage_percentage), format6)
            col = col + 1
            # Actual Production Datewise (per Kg)
            act_prod_per_kg = line['production_qty'] / (line['issue_qty'] if line['issue_qty'] != 0 else 1)
            sheet.write(row, col, round(act_prod_per_kg, 2), format6)
            # col = col + 1

            row = row + 1
            col = 0
            sl_no = sl_no + 1

        final_row = row
        final_col = 0

        sheet.merge_range(final_row, final_col, final_row, final_col + 2, 'TOTAL', format7)
        final_col = final_col + 3
        sheet.write(final_row, final_col, round(total_issue_rm_qty, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_stndard_prod_qty, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_stndard_prod_kg, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_act_prod_qty, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_act_prod_kg, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_variance_qty, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_variance_kg, 2), format7)
        final_col = final_col + 1
        total_prod_percentage = (total_act_prod_qty / (total_stndard_prod_qty if total_stndard_prod_qty != 0 else 1)) * 100
        sheet.write(final_row, final_col, '{0:,.2f}%'.format(total_prod_percentage), format7)
        final_col = final_col + 1
        total_waste_percentage = (100 - total_prod_percentage)
        sheet.write(final_row, final_col, '{0:,.2f}%'.format(total_waste_percentage), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, None, format7)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Production Variance Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=production.variance.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def production_variance_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.production_variance_report_sql(start_date, end_date, product_id, location_id)

        return self.env.ref(
            'custom_manufacturing_reports.production_variance_report_tmpl').with_context(landscape=True).report_action(
            self, data=data)

    def production_variance_report_sql(self, start_date, end_date, product_id, location_id):
        productFilter = ""
        if product_id:
            productFilter = "AND slmrl.product_id = %s" % product_id.id

        data_sql = """
                    SELECT slmh.date as date, slmrl.product_id as product_id, COALESCE(SUM(slmrl.qty), 0) AS issue_qty, COALESCE(SUM(slmrl.production_qty), 0) AS production_qty
                    FROM single_line_mo2_head slmh
                    JOIN single_line_mo_rm_line slmrl ON slmrl.head_id = slmh.id
                    WHERE slmh.state = 'done' AND slmh.date BETWEEN '{0}' AND '{1}' {2}
                    AND slmh.location_id = {3}
                    GROUP BY slmh.date, slmrl.product_id
                    ORDER BY slmh.date, slmrl.product_id
                    """.format(start_date, end_date, productFilter, location_id.id)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data_list = []

        for rec in data_res:
            vals = {
                'date': rec['date'],
                'product_name': self.env['product.product'].browse(rec['product_id']).name,
                'product_id': rec['product_id'],
                'issue_qty': rec['issue_qty'],
                'production_qty': rec['production_qty'],
            }
            data_list.append(vals)

        data = {
            'model': 'production.variance.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'location_name': self.location_id.name,
        }

        return data
