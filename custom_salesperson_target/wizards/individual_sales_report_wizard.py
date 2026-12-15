from odoo import fields, models, api, _, exceptions
from odoo.exceptions import ValidationError
import datetime
from datetime import datetime, timedelta
from itertools import groupby
import pytz

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class IndividualSalesReportWizard(models.TransientModel):
    _name = "individual.sales.report.wizard"
    _description = "Individual Sales Report Wizard"

    file_data = fields.Binary('Individual Sales Report Wizard')
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    salesperson_id = fields.Many2one('res.users', string='Salesperson')
    partner_id = fields.Many2one('res.partner', string='Customer',
                                 domain="[('type', '=', 'contact'), ('active', '=', True), ('customer_rank', '>', 0)]")

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

            if rec.end_date.year != rec.start_date.year:
                raise ValidationError(_('Date must be of same year.'))

    def individual_sales_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date
        salesperson_id = self.salesperson_id
        partner_id = self.partner_id

        # get data from sql
        data = self.individual_sales_report_sql(start_date, end_date, salesperson_id, partner_id)

        return self.env.ref(
            'custom_salesperson_target.individual_sales_report_id').with_context(landscape=False).report_action(self, data=data)

    def individual_sales_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        salesperson_id = self.salesperson_id
        partner_id = self.partner_id

        file_name = "Individual Sales Report.xlsx"
        file_pointer = BytesIO()

        # get data from sql
        data = self.individual_sales_report_sql(start_date, end_date, salesperson_id, partner_id)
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
        format7 = workbook.add_format({'font_size': 10, 'align': 'left', 'bold': True})
        format7.set_border()
        format8 = workbook.add_format({'font_size': 10, 'align': 'center', 'bold': True})
        format8.set_border()
        format9 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format9.set_border()

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        sheet1 = workbook.add_worksheet('Top Sheet for Individual Sales')

        sheet1.merge_range(0, 0, 2, 3, 'Top Sheet for Individual Sales', format0)

        sheet1.merge_range(3, 0, 3, 3, 'Period: {0} - {1}'.format(start_date, end_date), format2)

        sheet1.write(4, 0, 'Sl. No.', format2)
        sheet1.write(4, 1, 'Name', format2)
        sheet1.write(4, 2, 'Number of Invoices', format2)
        sheet1.write(4, 3, 'Sales Value', format2)

        sl_no = 1
        total_sales_value = 0

        row = 5
        col = 0

        for line in data['sales_summary_list']:
            sheet1.write(row, col, sl_no, format5)
            sheet1.write(row, col + 1, line['salesperson'], format4)
            sheet1.write(row, col + 2, line['no_of_invoices'], format5)
            sheet1.write(row, col + 3, round(line['sales_value'], 2), format6)
            total_sales_value = total_sales_value + line['sales_value']

            sl_no = sl_no + 1
            row = row + 1

        final_row = row
        final_col = 0

        sheet1.merge_range(final_row, final_col, final_row, final_col + 2, 'Total', format9)
        sheet1.write(final_row, final_col + 3, round(total_sales_value, 2), format9)

        sheet2 = workbook.add_worksheet('Individual Sales Report')

        sheet2.merge_range(0, 0, 2, 5, 'Individual Sales Report', format0)

        sheet2.merge_range(3, 0, 3, 5, 'Period: {0} - {1}'.format(start_date, end_date), format2)

        sheet2.write(4, 0, 'Sl. No.', format2)
        sheet2.write(4, 1, 'Particulars', format1)
        sheet2.write(4, 2, 'Ref. Person', format1)
        sheet2.write(4, 3, 'Inv. Number', format2)
        sheet2.write(4, 4, 'Date', format2)
        sheet2.write(4, 5, 'Total Sales', format3)

        sl_no = 1
        salesperson_id = 0
        total_sales_value = 0
        grand_sales_value = 0

        row = 5
        col = 0

        for line in data['sales_details_list']:
            if salesperson_id != 0 and salesperson_id != line['salesperson_id']:
                sheet2.merge_range(row, col, row, col + 4, 'Total', format9)
                sheet2.write(row, col + 5, round(total_sales_value, 2), format9)

                total_sales_value = 0
                row = row + 1

            sheet2.write(row, col, sl_no, format5)
            col = col + 1
            sheet2.write(row, col, line['partner_name'], format4)
            col = col + 1
            sheet2.write(row, col, line['salesperson'], format4)
            col = col + 1
            sheet2.write(row, col, line['invoice_name'], format5)
            col = col + 1
            sheet2.write(row, col, datetime.strptime(str(line['date']), '%Y-%m-%d').strftime('%d-%b-%Y'), format5)
            col = col + 1
            sheet2.write(row, col, round(line['sales_value'], 2), format6)

            total_sales_value = total_sales_value + line['sales_value']
            grand_sales_value = grand_sales_value + line['sales_value']

            sl_no = sl_no + 1
            row = row + 1
            col = 0
            salesperson_id = line['salesperson_id']

        sheet2.merge_range(row, col, row, col + 4, 'Total', format9)
        sheet2.write(row, col + 5, round(total_sales_value, 2), format9)
        total_sales_value = 0

        final_row = row + 1
        final_col = 0

        sheet2.merge_range(final_row, final_col, final_row, final_col + 4, 'Grand Total', format9)
        sheet2.write(final_row, final_col + 5, round(grand_sales_value, 2), format9)

        sheet3 = workbook.add_worksheet('Individual Salesperson Ranking')

        sheet3.merge_range(0, 0, 2, 7, 'Individual Salesperson Ranking', format0)

        sheet3.merge_range(3, 0, 3, 7, 'Period: {0} - {1}'.format(start_date, end_date), format2)

        sheet3.write(4, 0, 'Salesperson', format1)
        sheet3.write(4, 1, 'Target', format3)
        sheet3.write(4, 2, 'Sale', format3)
        sheet3.write(4, 3, 'Variance', format3)
        sheet3.write(4, 4, 'Percentage', format2)
        sheet3.write(4, 5, 'Total Collection', format3)
        sheet3.write(4, 6, 'Total Due', format3)
        sheet3.write(4, 7, 'Collection Percentage', format2)

        row = 5
        col = 0

        for line in data['salesperson_details_sales_list']:
            sheet3.write(row, col, line['salesperson'], format4)
            col = col + 1
            sheet3.write(row, col, round(line['target_amt'], 2), format6)
            col = col + 1
            sheet3.write(row, col, round(line['sales_value'], 2), format6)
            col = col + 1
            sheet3.write(row, col, round(line['variance'], 2), format6)
            col = col + 1
            sheet3.write(row, col, str(round(line['sale_perc'], 2)) + '%', format5)
            col = col + 1
            sheet3.write(row, col, round(line['total_collec'], 2), format6)
            col = col + 1
            sheet3.write(row, col, round(line['total_due'], 2), format6)
            col = col + 1
            sheet3.write(row, col, str(round(line['collec_perc'], 2)) + '%', format5)

            row = row + 1
            col = 0

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Individual Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=individual.sales.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def individual_sales_report_sql(self, start_date, end_date, salesperson_id, partner_id):
        salespersonFilter = ""
        partnerFilter = ""
        partnerFilter2 = ""

        if salesperson_id:
            salespersonFilter = "AND amv.invoice_user_id = {0}".format(salesperson_id.id)

        if partner_id:
            partnerFilter = "AND rpt.id = {0}".format(partner_id.id)
            partnerFilter2 = "AND amv.partner_id = {0}".format(partner_id.id)

        year = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%Y')
        month = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%m')

        sales_summary_sql = """
                        SELECT rp.name AS salesperson, COALESCE(tbl1.no_of_invoices, 0) AS no_of_invoices, COALESCE(SUM(tbl1.sales_value), 0) AS sales_value
                        FROM(
                            SELECT amv.invoice_user_id AS salesperson, COUNT(amv.id) AS no_of_invoices,
                            COALESCE(SUM(amv.amount_total_signed), 0) AS sales_value
                            FROM account_move AS amv
                            WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}' {2} {3}
                            AND amv.state = 'posted' AND amv.type in ('out_invoice', 'out_refund')
                            GROUP BY amv.invoice_user_id
                        ) tbl1
                        LEFT JOIN res_users AS ru ON ru.id = tbl1.salesperson
                        LEFT JOIN res_partner AS rp ON rp.id = ru.partner_id
                        GROUP BY rp.name, tbl1.no_of_invoices
                        ORDER BY rp.name
                                """.format(start_date, end_date, salespersonFilter, partnerFilter2)
        self.env.cr.execute(sales_summary_sql)
        sales_summary_list = self.env.cr.dictfetchall()

        sales_details_sql = """
                            SELECT rpt.name AS partner_name, tbl2.salesperson_id, tbl2.salesperson, tbl2.invoice_name, tbl2.date, COALESCE(SUM(tbl2.sales_value), 0) AS sales_value
                            FROM(
                                SELECT tbl1.partner, rp.id AS salesperson_id, rp.name AS salesperson, tbl1.invoice_name, tbl1.date, COALESCE(SUM(tbl1.sales_value), 0) AS sales_value
                                FROM(
                                    SELECT amv.partner_id AS partner, amv.invoice_user_id AS salesperson, amv.name AS invoice_name, amv.date AS date,
                                    COALESCE(SUM(amv.amount_total_signed), 0) AS sales_value
                                    FROM account_move AS amv
                                    WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}' {2}
                                    AND amv.state = 'posted' AND amv.type in ('out_invoice', 'out_refund')
                                    GROUP BY amv.invoice_user_id, amv.partner_id, amv.name, amv.date
                                ) tbl1
                                LEFT JOIN res_users AS ru ON ru.id = tbl1.salesperson
                                LEFT JOIN res_partner AS rp ON rp.id = ru.partner_id
                                GROUP BY tbl1.partner, rp.id, rp.name, tbl1.invoice_name, tbl1.date
                            ) tbl2
                            LEFT JOIN res_partner AS rpt ON rpt.id = tbl2.partner
                            WHERE rpt.customer_rank > 0 {3}
                            GROUP BY tbl2.partner, tbl2.salesperson, rpt.name, tbl2.invoice_name, tbl2.date, tbl2.salesperson_id
                            ORDER BY tbl2.salesperson, tbl2.date, tbl2.invoice_name, rpt.name
                            """.format(start_date, end_date, salespersonFilter, partnerFilter)
        self.env.cr.execute(sales_details_sql)
        sales_details_list = self.env.cr.dictfetchall()

        salesperson_details_sales_sql = """
                                SELECT tbl2.salesperson, COALESCE(SUM(tbl3.target_amt), 0) AS target_amt, COALESCE(SUM(tbl2.sales_value), 0) AS sales_value, COALESCE(SUM(COALESCE(tbl3.target_amt, 0) - tbl2.sales_value), 0) AS variance,
                                COALESCE(SUM(((tbl2.sales_value/NULLIF(tbl3.target_amt, 0))*100)), 0) AS sale_perc, COALESCE(SUM(tbl2.total_collec), 0) AS total_collec, COALESCE(SUM(tbl2.total_due), 0) AS total_due,
                                COALESCE(SUM(((NULLIF(tbl2.total_collec, 0)/tbl2.sales_value)*100)), 0) AS collec_perc
                                FROM(
                                    SELECT ru.id AS salesperson_id, rp.name AS salesperson, COALESCE(SUM(tbl1.sales_value), 0) AS sales_value, COALESCE(SUM(tbl1.total_collec), 0) AS total_collec, COALESCE(SUM(tbl1.total_due), 0) AS total_due
                                    FROM(
                                        SELECT amv.invoice_user_id AS salesperson, COALESCE(SUM(amv.amount_total_signed), 0) AS sales_value,
                                        COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) AS total_collec,
                                        COALESCE(SUM(amv.amount_residual_signed), 0) AS total_due
                                        FROM account_move AS amv
                                        WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}' {2} {5}
                                        AND amv.state = 'posted' AND amv.type in ('out_invoice', 'out_refund')
                                        GROUP BY amv.invoice_user_id
                                    ) tbl1
                                    LEFT JOIN res_users AS ru ON ru.id = tbl1.salesperson
                                    LEFT JOIN res_partner AS rp ON rp.id = ru.partner_id
                                    GROUP BY ru.id, rp.name
                                    ORDER BY rp.name
                                ) tbl2
                                LEFT JOIN (
                                    SELECT stl.salesperson_id, COALESCE(stl.target_amt, 0) AS target_amt
                                    FROM salesperson_target st
                                    JOIN salesperson_target_line stl ON stl.salesman_target_parent_id = st.id
                                    WHERE st.year='{3}' AND st.month='{4}'
                                    ORDER BY stl.salesperson_id, stl.target_amt
                                ) tbl3 ON tbl3.salesperson_id = tbl2.salesperson_id
                                GROUP BY tbl2.salesperson
                                ORDER BY tbl2.salesperson
                                """.format(start_date, end_date, salespersonFilter, year, month, partnerFilter2)
        self.env.cr.execute(salesperson_details_sales_sql)
        salesperson_details_sales_list = self.env.cr.dictfetchall()

        data = {
            'model': 'individual.sales.report.wizard',
            'form': self.read()[0],
            'sales_details_list': sales_details_list,
            'sales_summary_list': sales_summary_list,
            'salesperson_details_sales_list': salesperson_details_sales_list
        }

        return data
