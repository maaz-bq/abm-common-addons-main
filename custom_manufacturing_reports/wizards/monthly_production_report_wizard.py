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
    _name = "monthly.production.report.wizard"
    _description = "Monthly Production Report"

    file_data = fields.Binary('Production Variance Report')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def monthly_production_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date

        # get data from sql
        data = self.monthly_production_report_sql(start_date, end_date)

        return self.env.ref(
            'custom_manufacturing_reports.monthly_production_report_tmpl').with_context(landscape=True).report_action(
            self, data=data)

    def monthly_production_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date

        # get data from sql
        data = self.monthly_production_report_sql(start_date, end_date)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Monthly Production Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Monthly Production Report (%s - %s)' % (start_date, end_date))

        sheet.merge_range(0, 0, 1, 11, 'Monthly Production Report', format0)
        sheet.merge_range(2, 0, 2, 11, "{0} to {1}".format(start_date, end_date), format0)

        total_fg_quantity = 0
        total_fg_unit_cost = 0
        total_fg_production_cost = 0
        total_rm_unit_cost = 0
        total_rm_other_cost = 0
        total_rm_consume_qty = 0
        total_rm_consume_cost = 0
        total_rm_production_qty = 0
        total_rm_production_cost = 0
        total_rm_damage_qty = 0
        total_rm_damage_cost = 0

        # Finished Goods
        sheet.merge_range(9, 0, 9, 11, 'Finished Products', format0)
        sheet.write(10, 0, 'SL. No.', format2)
        sheet.merge_range(10, 1, 10, 4, 'Product', format1)
        sheet.write(10, 5, 'UOM', format1)
        sheet.merge_range(10, 6, 10, 8, 'Stock Account', format1)
        sheet.write(10, 9, 'Quantity', format1)
        sheet.write(10, 10, 'Unit Cost', format1)
        sheet.write(10, 11, 'Production Cost', format1)

        row = 11
        col = 0
        sl_no = 1

        for line in data['fg_data_res']:
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.merge_range(row, col, row, col+3, line['product_name'], format4)
            col = col + 4
            sheet.write(row, col, line['uom_name'], format4)
            col = col + 1
            sheet.merge_range(row, col, row, col+2, line['acc_name'], format4)
            col = col + 3
            sheet.write(row, col, line['total_qty'], format6)
            total_fg_quantity = total_fg_quantity + line['total_qty']
            col = col + 1
            sheet.write(row, col, line['avg_cost_price'], format6)
            total_fg_unit_cost = total_fg_unit_cost + line['avg_cost_price']
            col = col + 1
            sheet.write(row, col, line['total_cost_amt'], format6)
            total_fg_production_cost = total_fg_production_cost + line['total_cost_amt']
            col = col + 1

            row = row + 1
            col = 0
            sl_no = sl_no + 1

        # FG Total
        sheet.merge_range(row, col, row, col+8, 'Total', format7)
        col = col + 9
        sheet.write(row, col, round(total_fg_quantity, 2), format3)
        col = col + 1
        sheet.write(row, col, round(total_fg_unit_cost, 2), format3)
        col = col + 1
        sheet.write(row, col, round(total_fg_production_cost, 2), format3)

        # Raw Materials
        row = row + 2
        sheet.merge_range(row, 0, row, 11, 'Raw Materials', format0)
        row = row + 1

        sheet.write(row, 0, 'SL. No.', format2)
        sheet.write(row, 1, 'Product', format1)
        sheet.write(row, 2, 'UOM', format1)
        sheet.write(row, 3, 'Stock Account', format1)
        sheet.write(row, 4, 'Unit Cost', format1)
        sheet.write(row, 5, 'Other Cost', format1)
        sheet.write(row, 6, 'Consume Qty', format1)
        sheet.write(row, 7, 'Consume Cost', format1)
        sheet.write(row, 8, 'Production Qty', format1)
        sheet.write(row, 9, 'Production Cost', format1)
        sheet.write(row, 10, 'Damage Qty', format1)
        sheet.write(row, 11, 'Damage Cost', format1)

        row = row + 1
        col = 0
        sl_no = 1

        for line in data['rm_data_res']:
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['product_name'], format4)
            col = col + 1
            sheet.write(row, col, line['uom_name'], format4)
            col = col + 1
            sheet.write(row, col, line['acc_name'], format4)
            col = col + 1
            sheet.write(row, col, line['avg_unit_cost'], format6)
            total_rm_unit_cost = total_rm_unit_cost + line['avg_unit_cost']
            col = col + 1
            sheet.write(row, col, line['avg_other_cost'], format6)
            total_rm_other_cost = total_rm_other_cost + line['avg_other_cost']
            col = col + 1
            sheet.write(row, col, line['consume_qty'], format6)
            total_rm_consume_qty = total_rm_consume_qty + line['consume_qty']
            col = col + 1
            sheet.write(row, col, line['consume_cost'], format6)
            total_rm_consume_cost = total_rm_unit_cost + line['consume_cost']
            col = col + 1
            sheet.write(row, col, line['production_qty'], format6)
            total_rm_production_qty = total_rm_production_qty + line['production_qty']
            col = col + 1
            sheet.write(row, col, line['production_cost_amt'], format6)
            total_rm_production_cost = total_rm_production_cost + line['production_cost_amt']
            col = col + 1
            sheet.write(row, col, line['damage_qty'], format6)
            total_rm_damage_qty = total_rm_damage_qty + line['damage_qty']
            col = col + 1
            sheet.write(row, col, line['damage_cost_amt'], format6)
            total_rm_damage_cost = total_rm_damage_cost + line['damage_cost_amt']
            col = col + 1

            row = row + 1
            col = 0
            sl_no = sl_no + 1

        # RM Totals
        sheet.merge_range(row, 0, row, 3, 'Total', format7)
        sheet.write(row, 4, round(total_rm_unit_cost, 2), format3)
        sheet.write(row, 5, round(total_rm_other_cost, 2), format3)
        sheet.write(row, 6, round(total_rm_consume_qty, 2), format3)
        sheet.write(row, 7, round(total_rm_consume_cost, 2), format3)
        sheet.write(row, 8, round(total_rm_production_qty, 2), format3)
        sheet.write(row, 9, round(total_rm_production_cost, 2), format3)
        sheet.write(row, 10, round(total_rm_damage_qty, 2), format3)
        sheet.write(row, 11, round(total_rm_damage_cost, 2), format3)

        # Summary Totals
        sheet.merge_range(4, 0, 4, 3, "Finish Product Qty:", format8)
        sheet.merge_range(5, 0, 5, 3, "Production Cost (RM):", format8)
        sheet.merge_range(6, 0, 6, 3, "Production Cost (FG):", format8)
        sheet.merge_range(7, 0, 7, 3, "Cost Diff. (RM-FG):", format8)

        sheet.merge_range(4, 4, 4, 11, round(total_fg_quantity, 2), format3)
        sheet.merge_range(5, 4, 5, 11, round(total_rm_production_cost, 2), format3)
        sheet.merge_range(6, 4, 6, 11, round(total_fg_production_cost, 2), format3)
        sheet.merge_range(7, 4, 7, 11, round(total_rm_production_cost - total_fg_production_cost, 2), format3)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Monthly Production Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=monthly.production.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def monthly_production_report_sql(self, start_date, end_date):
        fg_data_sql = """
                    SELECT pt.name AS product_name, uom.name AS uom_name, CONCAT(coa.code,' ',coa.name) as acc_name, COALESCE(SUM(slmfg.qty), 0) AS total_qty, COALESCE(SUM(slmfg.cost_price*slmfg.qty)/NULLIF(SUM(slmfg.qty), 0), 0) AS avg_cost_price,
                    SUM(slmfg.cost_amt) AS total_cost_amt
                    FROM single_line_mo2_head slmh
                    LEFT JOIN single_line_mo_fg_line slmfg ON slmfg.head_id = slmh.id
                    LEFT JOIN product_product pp ON pp.id = slmfg.product_id
                    LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                    LEFT JOIN account_account coa ON coa.id = slmfg.stock_account_id
                    LEFT JOIN uom_uom uom ON uom.id = pt.uom_id
                    WHERE slmh.state = 'done' AND date BETWEEN '{0}' AND '{1}'
                    GROUP BY pt.name, uom.name, coa.code, coa.name
                    ORDER BY SUM(pt.categ_id)
                    """.format(start_date, end_date)
        self.env.cr.execute(fg_data_sql)
        fg_data_res = self.env.cr.dictfetchall()

        rm_data_sql = """
                        SELECT pt.name AS product_name, uom.name AS uom_name, CONCAT(coa.code,' ',coa.name) as acc_name,
                        COALESCE(SUM(slmrm.cost_price*slmrm.qty)/NULLIF(SUM(slmrm.qty), 0), 0) AS avg_unit_cost,
                        COALESCE(SUM(slmrm.other_cost*slmrm.qty)/NULLIF(SUM(slmrm.qty), 0), 0) AS avg_other_cost,
                        COALESCE(SUM(slmrm.qty), 0) AS consume_qty,
                        COALESCE(SUM(slmrm.cost_amt), 0) AS consume_cost,
                        COALESCE(SUM(slmrm.production_qty), 0) AS production_qty,
                        COALESCE(SUM(slmrm.production_cost_amt), 0) AS production_cost_amt,
                        COALESCE(SUM(slmrm.damage_qty), 0) AS damage_qty,
                        COALESCE(SUM(slmrm.damage_cost_amt), 0) AS damage_cost_amt
                        FROM single_line_mo2_head slmh
                        LEFT JOIN single_line_mo_rm_line slmrm ON slmrm.head_id = slmh.id
                        LEFT JOIN product_product pp ON pp.id = slmrm.product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        LEFT JOIN account_account coa ON coa.id = slmrm.stock_account_id
                        LEFT JOIN uom_uom uom ON uom.id = pt.uom_id
                        WHERE slmh.state = 'done' AND date BETWEEN '{0}' AND '{1}'
                        GROUP BY pt.name, uom.name, coa.code, coa.name
                        ORDER BY SUM(pt.categ_id)
                    """.format(start_date, end_date)
        self.env.cr.execute(rm_data_sql)
        rm_data_res = self.env.cr.dictfetchall()

        data = {
            'model': 'production.variance.report.wizard',
            'form': self.read()[0],
            'fg_data_res': fg_data_res,
            'rm_data_res': rm_data_res,
        }

        return data