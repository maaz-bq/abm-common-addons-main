from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class ShopWiseSalesReportWizard(models.TransientModel):
    _name = "shop.wise.sales.report.wizard"
    _description = "Sale Wise Sales Report Wizard"

    excel_file_data = fields.Binary('Branch wise Sales Report')

    start_date = fields.Date(string='From Date', required=True)
    end_date = fields.Date(string='To Date', required=True, default=fields.Date.context_today)
    team_id = fields.Many2one("crm.team", string='Branch Location')

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def shop_wise_sales_report_pdf(self):
        start_date = self.start_date
        end_date = self.end_date

        # get data from sql
        data = self.shop_wise_sales_report_sql(start_date, end_date)

        return self.env.ref(
            'custom_sale.shop_wise_sales_report_tmpl').with_context(landscape=True).report_action(self, data=data)

    def shop_wise_sales_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date

        file_name = "Branch wise Sales Report (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()
        # get data from sql
        data = self.shop_wise_sales_report_sql(start_date, end_date)
        workbook = xlsxwriter.Workbook(file_pointer)

        format0 = workbook.add_format({'font_size': 14, 'align': 'vcenter', 'bold': True})
        format0.set_align('center')
        format0.set_border()
        format1 = workbook.add_format({'font_size': 10, 'align': 'vcenter', 'bold': True})
        format1.set_align('center')
        format1.set_text_wrap()
        format1.set_border()
        format2 = workbook.add_format({'font_size': 10, 'align': 'vcenter'})
        format2.set_align('right')
        format2.set_border()
        format3 = workbook.add_format({'font_size': 10, 'align': 'right', 'bold': True})
        format3.set_border()

        sheet = workbook.add_worksheet('Branch wise Sales Report')

        start_date = data['start_date']
        end_date = data['end_date']

        sheet.merge_range(0, 0, 1, 5, 'Branch wise Sales Report ({0} - {1})'.format(start_date, end_date), format0)
        sheet.write(2, 0, 'BRANCH LOCATION', format1)
        sheet.write(2, 1, 'SOLD AMOUNT', format1)
        sheet.write(2, 2, 'RETURN AMOUNT', format1)
        sheet.write(2, 3, 'NET AMOUNT', format1)
        sheet.write(2, 4, 'PAID AMOUNT', format1)
        sheet.write(2, 5, 'DUE AMOUNT', format1)

        t_sold_amt = 0
        t_ret_amt = 0
        t_net_amt = 0
        t_paid_amt = 0
        t_due_amt = 0

        row = 3
        col = 0
        for rec in data['csr']:
            sheet.write(row, col, rec['team_name'], format2)
            sheet.write(row, col + 1, rec['sold_amt'], format2)
            t_sold_amt = t_sold_amt + rec['sold_amt']
            sheet.write(row, col + 2, rec['ret_amt'], format2)
            t_ret_amt = t_ret_amt + rec['ret_amt']
            sheet.write(row, col + 3, rec['sold_amt'] - rec['ret_amt'], format2)
            t_net_amt = t_net_amt + (rec['sold_amt'] - rec['ret_amt'])
            sheet.write(row, col + 4, rec['paid_amt'], format2)
            t_paid_amt = t_paid_amt + rec['paid_amt']
            sheet.write(row, col + 5, rec['due_amt'], format2)
            t_due_amt = t_due_amt + rec['due_amt']
            row = row + 1

        final_row = row
        final_col = 0
        sheet.write(final_row, final_col, 'Total', format3)
        sheet.write(final_row, final_col + 1, t_sold_amt, format3)
        sheet.write(final_row, final_col + 2, t_ret_amt, format3)
        sheet.write(final_row, final_col + 3, t_net_amt, format3)
        sheet.write(final_row, final_col + 4, t_paid_amt, format3)
        sheet.write(final_row, final_col + 5, t_due_amt, format3)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'excel_file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Branch wise Sales Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=shop.wise.sales.report.wizard&field=excel_file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def shop_wise_sales_report_sql(self, start_date, end_date):
        team_filter = ""
        if self.team_id:
            team_filter = "AND team_id = %s" % self.team_id.id

        # old sql
        # data_sql = """
        #             SELECT so.shop_id,
        #             SUM(CASE WHEN am.type = 'out_invoice' THEN COALESCE(aml.price_total, 0) ELSE 0 END) AS sold_amt,
        #             SUM(CASE WHEN am.type = 'out_refund' THEN COALESCE(aml.price_total, 0) ELSE 0 END) AS ret_amt,
        #             COALESCE(SUM(am.amount_residual_signed), 0) as due_amt
        #             FROM sale_order so
        #             JOIN sale_order_line sol ON sol.order_id = so.id
        #             JOIN sale_order_line_invoice_rel soli_rel ON soli_rel.order_line_id = sol.id
        #             JOIN account_move_line aml ON aml.id = soli_rel.invoice_line_id
        #             JOIN account_move am ON am.id = aml.move_id
        #             WHERE am.type IN ('out_invoice', 'out_refund') AND am.state='posted' AND
        #             DATE(so.date_order) BETWEEN '{0}' AND '{1}' {2}
        #             GROUP BY so.shop_id
        #             """.format(start_date, end_date, shop_filter)

        data_sql = """
                    SELECT
                        ctm.name AS team_name, 
                        SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS sold_amt,
                        SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amv.amount_total_signed, 0) ELSE 0 END) AS ret_amt,
                        COALESCE(SUM(amv.amount_total_signed - amv.amount_residual_signed), 0) as paid_amt,
                        COALESCE(SUM(amv.amount_residual_signed), 0) as due_amt
                    FROM account_move AS amv
                    JOIN crm_team AS ctm ON ctm.id = amv.team_id
                    WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                    AND amv.state = 'posted'
                    AND amv.type in ('out_invoice','out_refund')
                    {2}
                    GROUP BY ctm.name
                    ORDER BY ctm.name
                    """.format(start_date, end_date, team_filter)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        data_list = []

        for d in data_res:
            vals = {
                'team_name': d['team_name'],
                'sold_amt': d['sold_amt'],
                'ret_amt': (-1) * d['ret_amt'],
                'net_amt': d['sold_amt'] - ((-1) * d['ret_amt']),
                'paid_amt': d['paid_amt'],
                'due_amt': d['due_amt']
            }
            data_list.append(vals)

        data = {
            'model': "shop.wise.sales.report.wizard",
            'form': self.read()[0],
            'csr': data_list,
            'start_date': datetime.datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
            'end_date': datetime.datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y'),
        }
        return data
