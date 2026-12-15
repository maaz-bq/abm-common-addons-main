from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from datetime import datetime, date

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class ProductionCostStatementReportWizard(models.TransientModel):
    _name = "production.cost.statement.report.wizard"
    _description = "Production Cost Statement Report"

    def _get_year(self):
        """ Get company start year and display_year from res_company """
        year_list = []
        company = self.env.company
        if company.start_date:
            # start_year = int(str(company.start_date).split("-")[0])
            start_year = company.start_date.year
            if company.display_year:
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
        else:
            if company.display_year:
                start_year = datetime.today().year
                display_years = company.display_year
                for i in range(start_year, start_year + display_years, 1):
                    list_format = '%s' % i, i
                    year_list.append(list_format)
            else:
                list_format = '%s' % datetime.today().year, datetime.today().year
                year_list.append(list_format)
        return year_list

    year = fields.Selection(_get_year, string="Year", default=str(datetime.today().year), required=True)
    file_data = fields.Binary('Production Cost Statement Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    location_id = fields.Many2one('stock.location', string='Location', required=True,
                                  domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def production_cost_statement_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        product_id = self.product_id
        location_id = self.location_id

        # get data from sql
        data = self.production_cost_statement_report_sql(start_date, end_date, product_id, location_id)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Production Cost Statement Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Production Cost Statement Report (%s - %s)' % (start_date, end_date))

        sheet.merge_range(0, 0, 0, 12, 'Production Cost Statement Report', format0)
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
        sheet.merge_range(9, 8, 9, 9, 'CostStatement/Shortfall', format2)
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
        total_cost_statement_qty = 0
        total_cost_statement_kg = 0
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
            # Cost Statement / Shortfall
            # Quantity
            cost_statement_qty = (line['issue_qty'] * 7.7) - line['production_qty']
            sheet.write(row, col, round(cost_statement_qty, 2), format6)
            total_cost_statement_qty = total_cost_statement_qty + round(cost_statement_qty, 2)
            col = col + 1
            # Cost Statement / Shortfall
            # KG
            cost_statement_kg = line['issue_qty'] - (line['production_qty'] / 7.7)
            sheet.write(row, col, round(cost_statement_kg, 2), format6)
            total_cost_statement_kg = total_cost_statement_kg + round(cost_statement_kg, 2)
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
        sheet.write(final_row, final_col, round(total_cost_statement_qty, 2), format7)
        final_col = final_col + 1
        sheet.write(final_row, final_col, round(total_cost_statement_kg, 2), format7)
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
            'name': 'Production Cost Statement Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=production.cost.statement.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def production_cost_statement_report_pdf(self):
        year = int(self.year)
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
        self.start_date = start_date
        self.end_date = end_date

        start_date = start_date
        end_date = end_date
        location_id = self.location_id

        # get data from sql
        data = self.production_cost_statement_report_sql(year, start_date, end_date, location_id)

        return self.env.ref(
            'custom_manufacturing_reports.production_cost_statement_report_tmpl').with_context(landscape=True).report_action(
            self, data=data)

    def production_cost_statement_report_sql(self, year, start_date, end_date, location_id):
        data_list = []

        data_sql = """
                    SELECT mnth_no, mnth, part, item_id, item_name, unit, rate, qty, total_amt
                    FROM (
                        (SELECT mnth_no, mnth, 1 as part, item_id::VARCHAR as item_id, item_name, unit, rate, SUM(qty) as qty, SUM(qty*rate) as total_amt
                            FROM(
                                SELECT slmh.date as date, EXTRACT(MONTH FROM slmh.date) as mnth_no, TO_CHAR(slmh.date, 'Mon') AS mnth,
                                slmrl.product_id as item_id,
                                pt.name as item_name,
                                uom.name as unit,
                                CAST ((slmrl.cost_price+slmrl.other_cost) AS DOUBLE PRECISION) AS rate,
                                CAST(slmrl.qty AS DOUBLE PRECISION) AS qty
                                FROM single_line_mo2_head slmh
                                JOIN single_line_mo_rm_line slmrl ON slmrl.head_id = slmh.id
                                JOIN product_product pp ON pp.id = slmrl.product_id
                                JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                JOIN uom_uom uom ON uom.id = pt.uom_id
                                WHERE slmh.state = 'done' AND slmh.date BETWEEN '{0}' AND '{1}'
                                AND slmh.location_id = {2}
                                ORDER BY slmh.date, slmrl.product_id
                            ) tbl1
                        GROUP BY mnth_no, mnth, item_id, item_name, unit, rate
                        ORDER BY mnth_no, item_name)
                        UNION ALL
                        (SELECT mnth_no, mnth, 2 as part, item_id, item_name, '' as unit, 0 as rate, 0 as qty, SUM(dr_amt-cr_amt) as total_amt
                            FROM(
                                SELECT amvl.date,EXTRACT(MONTH FROM amvl.date) as mnth_no, TO_CHAR(amvl.date, 'Mon') AS mnth, coa.name AS item_name, 
                                coa.code as item_id,
                                COALESCE(amvl.debit, 0) AS dr_amt,
                                COALESCE(amvl.credit,0) AS cr_amt
                                FROM account_move_line amvl
                                JOIN account_account coa ON coa.id = amvl.account_id
                                WHERE amvl.parent_state = 'posted' AND coa.is_production_acc = true AND amvl.date BETWEEN '{0}' AND '{1}'
                                ORDER BY amvl.date, coa.code
                            ) tbl2
                        GROUP BY mnth_no, mnth, item_id, item_name
                        ORDER BY mnth_no, item_name)
                        UNION ALL
                        (SELECT mnth_no, mnth, 3 as part, item_id::VARCHAR as item_id, item_name, unit, rate, SUM(qty) as qty, SUM(qty*rate) as total_amt
                            FROM(
                                SELECT slmh.date as date, EXTRACT(MONTH FROM slmh.date) as mnth_no, TO_CHAR(slmh.date, 'Mon') AS mnth,
                                slmrl.product_id as item_id,
                                pt.name as item_name,
                                uom.name as unit,
                                CAST ((slmrl.cost_price) AS DOUBLE PRECISION) AS rate,
                                CAST(slmrl.qty AS DOUBLE PRECISION) AS qty
                                FROM single_line_mo2_head slmh
                                JOIN single_line_mo_fg_line slmrl ON slmrl.head_id = slmh.id
                                JOIN product_product pp ON pp.id = slmrl.product_id
                                JOIN product_template pt ON pt.id = pp.product_tmpl_id
                                JOIN uom_uom uom ON uom.id = pt.uom_id
                                WHERE slmh.state = 'done' AND slmh.date BETWEEN '{0}' AND '{1}'
                                AND slmh.location_id = {2}
                                ORDER BY slmh.date, slmrl.product_id
                            ) tbl3
                            GROUP BY mnth_no, mnth, item_id, item_name, unit, rate
                            ORDER BY mnth_no, item_name)
                            ) tbl5
                    ORDER BY mnth_no, mnth, part, item_name
                    """.format(start_date, end_date, location_id.id)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        # data_sql = """
        #             SELECT slmh.date as date, slmrl.product_id as product_id, COALESCE(SUM(slmrl.qty), 0) AS issue_qty, COALESCE(SUM(slmrl.production_qty), 0) AS production_qty
        #             FROM single_line_mo2_head slmh
        #             JOIN single_line_mo_rm_line slmrl ON slmrl.head_id = slmh.id
        #             WHERE slmh.state = 'done' AND slmh.date BETWEEN '{0}' AND '{1}' {2}
        #             AND slmh.location_id = {3}
        #             GROUP BY slmh.date, slmrl.product_id
        #             ORDER BY slmh.date, slmrl.product_id
        #             """.format(start_date, end_date, location_id.id)
        # self.env.cr.execute(data_sql)
        # data_res = self.env.cr.dictfetchall()
        #
        for rec in data_res:
            vals = {
                'month': rec['mnth'],
                'part': rec['part'],
                'item_id': rec['item_id'],
                'item_name': rec['item_name'],
                'unit': rec['unit'],
                'rate': rec['rate'],
                'qty': round(rec['qty'], 2),
                'total_amt': round(rec['total_amt'], 2),
            }
            data_list.append(vals)

        data = {
            'model': 'production.cost.statement.report.wizard',
            'form': self.read()[0],
            'csr': data_list,
            'location_name': self.location_id.name,
            'year': year,
        }

        return data
