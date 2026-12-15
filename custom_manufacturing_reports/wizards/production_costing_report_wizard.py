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


class ProductionCostingReportWizard(models.TransientModel):
    _name = "production.costing.report.wizard"
    _description = "Production Costing Report"

    file_data = fields.Binary('Production Costing Report')
    start_date = fields.Date(string='Start Date', default=fields.Date.context_today)
    end_date = fields.Date(string='End Date', default=fields.Date.context_today)
    # location_id = fields.Many2one('stock.location', string='Location', required=True,
    #                               domain="[('usage', '=', 'internal'), ('state', '=', 'done')]")

    # def get_product_domain(self):
    #     prod_ids = []
    #     prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
    #     if prod_std_obj:
    #         prod_ids = prod_std_obj.mapped('product_id').ids
    #     return [('state', '=', 'approve'),('product_group', '=', 'product'), ('id', 'in', prod_ids)]
    #
    # product_id = fields.Many2one('product.product', string='Finished Goods', domain=get_product_domain)

    @api.constrains('start_date', 'end_date')
    def date_constrains(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    def production_costing_report_excel(self):
        start_date = self.start_date
        end_date = self.end_date
        #product_id = self.product_id
        # location_id = self.location_id

        # get data from sql
        data = self.production_costing_report_sql(start_date, end_date)
        extra_data = self.production_costing_report_sql_others(start_date, end_date)

        start_date = datetime.strptime(str(start_date), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_date = datetime.strptime(str(end_date), '%Y-%m-%d').strftime('%d-%b-%Y')

        file_name = "Production Costing Report (%s - %s).xlsx" % (start_date, end_date)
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

        sheet = workbook.add_worksheet('Production Costing Report (%s - %s)' % (start_date, end_date))
        sheet.merge_range(0, 0, 1, 22, "Production Costing Report", format0)
        sheet.merge_range(2, 0, 3, 9, 'Start Date: %s' % start_date, format2)
        sheet.merge_range(2, 10, 3, 22, 'End Date: %s' % end_date, format2)

        sheet.merge_range(4, 0, 5, 0, 'SL', format2)
        sheet.merge_range(4, 1, 5, 1, 'Finished Product', format2)
        sheet.merge_range(4, 2, 5, 2, 'Quantity', format2)

        sheet.merge_range(4, 3, 5, 3, 'Production/RM Cost', format2)
        sheet.merge_range(4, 4, 5, 4, 'Wastage Cost', format2)
        sheet.merge_range(4, 5, 5, 5, 'Electricity Bill', format2)
        sheet.merge_range(4, 6, 5, 6, 'Labour Charge', format2)
        sheet.merge_range(4, 7, 5, 7, 'Wages', format2)
        sheet.merge_range(4, 8, 5, 8, 'Accessories', format2)
        sheet.merge_range(4, 9, 5, 9, 'Packaging', format2)
        sheet.merge_range(4, 10, 5, 10, 'Factory Overhead', format2)

        sheet.merge_range(4, 11, 5, 11, 'Total Cost', format2)
        sheet.merge_range(4, 12, 5, 12, 'Per Unit Cost', format2)
        sheet.merge_range(4, 13, 5, 13, 'Sales Qty.', format2)
        sheet.merge_range(4, 14, 5, 14, 'Sales Amount (Total)', format2)

        sheet.merge_range(4, 15, 5, 15, 'RM Cost (%)', format2)
        sheet.merge_range(4, 16, 5, 16, 'Wastage Cost (%)', format2)
        sheet.merge_range(4, 17, 5, 17, 'Electricity Bill (%)', format2)
        sheet.merge_range(4, 18, 5, 18, 'Labour Charge (%)', format2)
        sheet.merge_range(4, 19, 5, 19, 'Wages (%)', format2)
        sheet.merge_range(4, 20, 5, 20, 'Accessories (%)', format2)
        sheet.merge_range(4, 21, 5, 21, 'Packaging (%)', format2)
        sheet.merge_range(4, 22, 5, 22, 'Factory Overhead (%)', format2)

        row = 6
        col = 0
        sl_no = 1

        try:
            total_rm_cost = float('.'.join(str(ele) for ele in extra_data['total_rm_cost']))
        except:
            total_rm_cost = extra_data['total_rm_cost']

        try:
            total_electricity_cost = float('.'.join(str(ele) for ele in extra_data['total_electricity_cost']))
        except:
            total_electricity_cost = extra_data['total_electricity_cost']

        try:
            total_labour_wages_cost = float('.'.join(str(ele) for ele in extra_data['total_labour_wages_cost']))
        except:
            total_labour_wages_cost = extra_data['total_labour_wages_cost']

        try:
            total_wages_cost = float('.'.join(str(ele) for ele in extra_data['total_wages_cost']))
        except:
            total_wages_cost = extra_data['total_wages_cost']

        try:
            total_accessories_cost = float('.'.join(str(ele) for ele in extra_data['total_accessories_cost']))
        except:
            total_accessories_cost = extra_data['total_accessories_cost']

        try:
            total_packaging_cost = float('.'.join(str(ele) for ele in extra_data['total_packaging_cost']))
        except:
            total_packaging_cost = extra_data['total_packaging_cost']

        try:
            total_fec_overhead_cost = float('.'.join(str(ele) for ele in extra_data['total_fec_overhead_cost']))
        except:
            total_fec_overhead_cost = extra_data['total_fec_overhead_cost']

        line_qty_net = 0
        line_cost_net = 0
        line_damage_net = 0
        line_electricity_net = 0
        line_labour_net = 0
        line_wages_net = 0
        line_accessories_net = 0
        line_packaging_net = 0
        line_fac_overhead_net = 0
        line_total_net = 0

        line_sale_qty_net = 0
        line_sale_amt_net = 0

        for line in data['csr']:
            line_qty = line['qty']
            line_cost = line['cost_amt']
            line_damage = line['damage_amt']
            line_electricity_cost =  round((total_electricity_cost/total_rm_cost) * line_cost ,2)
            line_labour_wages_cost = round((total_labour_wages_cost/total_rm_cost) * line_cost ,2)
            line_wages_cost = round((total_wages_cost/total_rm_cost) * line_cost ,2)
            line_accessories_cost = round((total_accessories_cost/total_rm_cost) * line_cost ,2)
            line_packaging_cost = round((total_packaging_cost/total_rm_cost) * line_cost ,2)
            line_fec_overhead_cost = round((total_fec_overhead_cost/total_rm_cost) * line_cost ,2)
            #----------- sale part
            line_sale_qty = line['total_sale_qty']
            line_sale_amt = line['total_sale_amt']

            line_total = line_cost+line_damage+line_electricity_cost+line_labour_wages_cost+line_wages_cost+line_accessories_cost+line_packaging_cost+line_fec_overhead_cost
            per_unit_price = round(line_total / line_qty, 2)

            # line_sale_qty = 0 #line['sale_qty']
            # line_sale_amt =0 #line['sale_amt']

            rm_percent = 0
            if line_total > 0 and line_cost > 0:
                rm_percent = round((line_cost / line_total) * 100,2)
            damage_percent = 0
            if line_total > 0 and line_damage > 0:
                damage_percent = round((line_damage / line_total) * 100,2)
            electricity_percent = 0
            if line_total > 0 and line_electricity_cost > 0:
                electricity_percent = round((line_electricity_cost / line_total) * 100,2)
            labour_wages_percent = 0
            if line_total > 0 and line_labour_wages_cost > 0:
                labour_wages_percent = round((line_labour_wages_cost / line_total) * 100,2)
            line_wages_percent = 0
            if line_total > 0 and line_wages_cost > 0:
                line_wages_percent = round((line_wages_cost / line_total) * 100,2)
            accessories_percent = 0
            if line_total > 0 and line_accessories_cost > 0:
                accessories_percent = round((line_accessories_cost / line_total) * 100,2)
            packaging_percent = 0
            if line_total > 0 and line_packaging_cost > 0:
                packaging_percent = round((line_packaging_cost / line_total) * 100,2)
            fac_overhead_percent = 0
            if line_total > 0 and line_fec_overhead_cost > 0:
                fac_overhead_percent = round((line_fec_overhead_cost / line_total) * 100,2)

            #----------- Net total bottom
            line_qty_net += line_qty
            line_cost_net += line_cost
            line_damage_net += line_damage
            line_electricity_net += line_electricity_cost
            line_labour_net += line_labour_wages_cost
            line_wages_net += line_wages_cost
            line_accessories_net += line_accessories_cost
            line_packaging_net += line_packaging_cost
            line_fac_overhead_net += line_fec_overhead_cost
            line_total_net += line_total

            line_sale_qty_net += line_sale_qty
            line_sale_amt_net += line_sale_amt

            #---------------- first part
            sheet.write(row, col, sl_no, format5)
            col = col + 1
            sheet.write(row, col, line['name'], format4)
            col = col + 1
            sheet.write(row, col, line_qty, format4)
            col = col + 1
            # ----------- all cost
            sheet.write(row, col, line_cost, format5)
            col = col + 1
            sheet.write(row, col, line_damage, format5)
            col = col + 1
            sheet.write(row, col, line_electricity_cost, format5)
            col = col + 1
            sheet.write(row, col, line_labour_wages_cost, format5)
            col = col + 1
            sheet.write(row, col, line_wages_cost, format5)
            col = col + 1
            sheet.write(row, col, line_accessories_cost, format5)
            col = col + 1
            sheet.write(row, col, line_packaging_cost, format5)
            col = col + 1
            sheet.write(row, col, line_fec_overhead_cost, format5)
            col = col + 1
            #------- middle part
            sheet.write(row, col, line_total, format5)
            col = col + 1
            sheet.write(row, col, per_unit_price, format5)
            col = col + 1
            sheet.write(row, col,line_sale_qty, format5)
            col = col + 1
            sheet.write(row, col,line_sale_amt, format5)
            col = col + 1
            #----------- percent
            sheet.write(row, col, rm_percent,format5)
            col = col + 1
            sheet.write(row, col, damage_percent, format5)
            col = col + 1
            sheet.write(row, col, electricity_percent, format5)
            col = col + 1
            sheet.write(row, col, labour_wages_percent, format5)
            col = col + 1
            sheet.write(row, col, line_wages_percent, format5)
            col = col + 1
            sheet.write(row, col, accessories_percent, format5)
            col = col + 1
            sheet.write(row, col, packaging_percent, format5)
            col = col + 1
            sheet.write(row, col, fac_overhead_percent, format5)
            col = col + 1
            #-----------------
            row = row + 1
            col = 0
            sl_no = sl_no + 1

        #--------------- bottom net total
        line_qty_net = round(line_qty_net, 2)
        line_cost_net = round(line_cost_net, 2)
        line_damage_net = round(line_damage_net, 2)
        line_electricity_net = round(line_electricity_net, 2)
        line_labour_net = round(line_labour_net, 2)
        line_wages_net = round(line_wages_net, 2)
        line_accessories_net = round(line_accessories_net, 2)
        line_packaging_net = round(line_packaging_net, 2)
        line_fac_overhead_net = round(line_fac_overhead_net, 2)
        line_total_net = round(line_total_net, 2)

        if line_qty_net > 0:
            per_net = line_total_net / line_qty_net
        else:
            per_net = line_total_net

        per_unit_net = round(per_net, 2)

        line_sale_qty_net = round(line_sale_qty_net, 2)
        line_sale_amt_net = round(line_sale_amt_net, 2)

        rm_percent_net = 0
        if line_total_net > 0 and line_cost_net > 0:
            rm_percent_net = round((line_cost_net / line_total_net) * 100, 2)
        damage_percent_net = 0
        if line_total_net > 0 and line_damage_net > 0:
            damage_percent_net = round((line_damage_net / line_total_net) * 100, 2)
        electricity_percent_net = 0
        if line_total_net > 0 and line_electricity_net > 0:
            electricity_percent_net = round((line_electricity_net / line_total_net) * 100, 2)
        labour_wages_percent_net = 0
        if line_total_net > 0 and line_labour_net > 0:
            labour_wages_percent_net = round((line_labour_net / line_total_net) * 100, 2)
        line_wages_percent_net = 0
        if line_total_net > 0 and line_wages_net > 0:
            line_wages_percent_net = round((line_wages_net / line_total_net) * 100, 2)
        accessories_percent_net = 0
        if line_total_net > 0 and line_accessories_net > 0:
            accessories_percent_net = round((line_accessories_net / line_total_net) * 100, 2)
        packaging_percent_net = 0
        if line_total_net > 0 and line_packaging_net > 0:
            packaging_percent_net = round((line_packaging_net / line_total_net) * 100, 2)
        fac_overhead_percent_net = 0
        if line_total_net > 0 and line_fac_overhead_net > 0:
            fac_overhead_percent_net = round((line_fac_overhead_net / line_total_net) * 100, 2)

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format2)
        sheet.write(final_row, 2, line_qty_net, format2)
        sheet.write(final_row, 3, line_cost_net, format2)
        sheet.write(final_row, 4, line_damage_net, format2)
        sheet.write(final_row, 5, line_electricity_net, format2)
        sheet.write(final_row, 6, line_labour_net, format2)
        sheet.write(final_row, 7, line_wages_net, format2)
        sheet.write(final_row, 8, line_accessories_net, format2)
        sheet.write(final_row, 9, line_packaging_net, format2)
        sheet.write(final_row, 10, line_fac_overhead_net, format2)
        sheet.write(final_row, 11, line_total_net, format2)
        sheet.write(final_row, 12, per_unit_net, format2)
        sheet.write(final_row, 13, line_sale_qty_net, format2)
        sheet.write(final_row, 14, line_sale_amt_net, format2)
        sheet.write(final_row, 15, rm_percent_net, format2)
        sheet.write(final_row, 16, damage_percent_net, format2)
        sheet.write(final_row, 17, electricity_percent_net, format2)
        sheet.write(final_row, 18, labour_wages_percent_net, format2)
        sheet.write(final_row, 19, line_wages_percent_net, format2)
        sheet.write(final_row, 20, accessories_percent_net, format2)
        sheet.write(final_row, 21, packaging_percent_net, format2)
        sheet.write(final_row, 22, fac_overhead_percent_net, format2)

        #------------------
        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Production Costing Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=production.costing.report.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def production_costing_report_sql(self, start_date, end_date ):
        prod_ids = []
        prod_std_obj = self.env['single.line.mo2.std.head'].search([('state', '=', 'done')])
        if prod_std_obj:
            prod_ids = prod_std_obj.mapped('product_id').ids

        productFilter = ""
        # if product_id:
        #     productFilter = "AND sl.product_id = %s" % product_id.id
        # else:
        #     if len(prod_ids) > 1:
        #         productFilter = "AND sl.product_id in {0}".format(tuple(prod_ids))
        #     elif len(prod_ids) == 1:
        #         productFilter = "AND sl.product_id = %s" % prod_ids[0]

        # data_sql = """
        # SELECT pid, name, sum(qty) as qty, sum(cost_amt) as cost_amt, sum(damage_amt) as damage_amt
        # FROM (
        #     select pt.id as pid, pt.name as name,qty,ROUND(cost_amt::NUMERIC, 2) as cost_amt, ROUND(coalesce(damage_cost_amt,0)::NUMERIC,2) as damage_amt
        #         from single_line_mo_fg_line sl
        #         join single_line_mo2_head hd on sl.head_id = hd.id
        #         join product_product pp on sl.product_id = pp.id
        #         join product_template pt on pp.product_tmpl_id = pt.id
        #         WHERE hd.state = 'done' AND hd.date BETWEEN '{0}' AND '{1}' AND pt.state = 'approve' AND pt.active = True
        #     ) tbl1 GROUP BY pid, name
        #             """.format(start_date, end_date)
        data_sql = """        
                SELECT v1.pid, v1.name, v1.qty, v1.cost_amt, v1.damage_amt, coalesce(v2.total_sale_qty,0) as total_sale_qty, coalesce(v2.total_sale_amt,0) as total_sale_amt
                FROM (
                    SELECT pid, name, sum(qty) as qty, sum(cost_amt) as cost_amt, sum(damage_amt) as damage_amt
                    FROM (
                        select pt.id as pid, pt.name as name,qty,ROUND(cost_amt::NUMERIC, 2) as cost_amt, ROUND(coalesce(damage_cost_amt,0)::NUMERIC,2) as damage_amt
                            from single_line_mo_fg_line sl
                            join single_line_mo2_head hd on sl.head_id = hd.id
                            join product_product pp on sl.product_id = pp.id
                            join product_template pt on pp.product_tmpl_id = pt.id
                        WHERE hd.state = 'done' AND hd.date BETWEEN '{0}' AND '{1}' AND pt.state = 'approve' AND pt.active = True
                    ) tbl1 GROUP BY pid, name
                ) v1
                LEFT JOIN (
                    SELECT
                        pt.id AS pt_id,	
                        (SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity, 0) ELSE 0 END) - SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity, 0) ELSE 0 END)) as  total_sale_qty,
                        (SUM(CASE WHEN amv.type = 'out_invoice' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END) - SUM(CASE WHEN amv.type = 'out_refund' THEN COALESCE(amvl.quantity * amvl.price_unit, 0) ELSE 0 END)) as total_sale_amt
                    FROM account_move amv
                    JOIN account_move_line amvl ON amvl.move_id = amv.id
                    JOIN product_product pp on amvl.product_id = pp.id
                    JOIN product_template pt on pp.product_tmpl_id = pt.id
                    JOIN res_partner rp ON rp.id = amv.partner_id
                    WHERE DATE(amv.date) BETWEEN '{0}' AND '{1}'
                    AND amv.state = 'posted'
                    AND amv.type in ('out_invoice','out_refund')
                    AND amvl.account_internal_type NOT IN ('receivable', 'payable')
                    AND rp.customer_rank > 0
                    GROUP BY pt.id
                ) v2 ON v1.pid=v2.pt_id
                            """.format(start_date, end_date)


        #print('data_sql------',data_sql)
        self.env.cr.execute(data_sql)
        data_res = self.env.cr.dictfetchall()

        # total_sale_qty = res3['sold_qty'],
        # total_sale_amt = res3['sold_amt'],

        #------------------
        # total_rm_cost=0
        # data_sql2 = """
        #         SELECT sum(cost_amt) as total_rm_cost
        #         FROM (
        #             select pt.id as pid, pt.name as name,qty,ROUND(cost_amt::NUMERIC, 2) as cost_amt, ROUND(coalesce(damage_cost_amt,0)::NUMERIC,2) as damage_amt
        #                 from single_line_mo_fg_line sl
        #                 join single_line_mo2_head hd on sl.head_id = hd.id
        #                 join product_product pp on sl.product_id = pp.id
        #                 join product_template pt on pp.product_tmpl_id = pt.id
        #                 WHERE hd.state = 'done' AND hd.date BETWEEN '{0}' AND '{1}' AND pt.state = 'approve' AND pt.active = True
        #             ) tbl1
        #                     """.format(start_date, end_date)
        # self.env.cr.execute(data_sql2)
        # data_res2 = self.env.cr.dictfetchall()
        # for res2 in data_res2:
        #     total_rm_cost = res2['total_rm_cost']
        #
        # # ------------------ extra cost
        # total_electricity_cost = 0
        # total_labour_wages_cost = 0
        # total_other_cost_cost = 0
        # data_sql3 = """
        #         SELECT acc.production_extra_cost_category as type, sum(debit-credit) as balance
        #         FROM account_move amv
        #         JOIN account_move_line amvl ON (amvl.move_id=amv.id)
        #         JOIN account_account acc ON (acc.id=amvl.account_id)
        #         WHERE amv.state='posted'
        #         AND DATE(amv.date) >= '{0}'
        #         AND DATE(amv.date) <= '{1}'
        #         AND acc.production_extra_cost_category in ('electricity','labour_wages','other_cost')
        #         GROUP BY acc.production_extra_cost_category,amvl.account_id
        #        """.format(start_date, end_date)
        # self.env.cr.execute(data_sql3)
        # data_res3 = self.env.cr.dictfetchall()
        # for res3 in data_res3:
        #     type = res3['type']
        #     if type == 'electricity':
        #         total_electricity_cost = res3['balance']
        #     elif type == 'labour_wages':
        #         total_labour_wages_cost = res3['balance']
        #     elif type == 'other_cost':
        #         total_other_cost_cost = res3['balance']

        data = {
            'model': 'production.costing.report.wizard',
            'form': self.read()[0],
            'csr': data_res
        }

        return data
    def production_costing_report_sql_others(self, start_date, end_date ):

        # ------------------
        total_rm_cost = 0
        data_sql2 = """        
                        SELECT sum(cost_amt) as total_rm_cost
                        FROM (
                            select pt.id as pid, pt.name as name,qty,ROUND(cost_amt::NUMERIC, 2) as cost_amt, ROUND(coalesce(damage_cost_amt,0)::NUMERIC,2) as damage_amt
                                from single_line_mo_fg_line sl
                                join single_line_mo2_head hd on sl.head_id = hd.id
                                join product_product pp on sl.product_id = pp.id
                                join product_template pt on pp.product_tmpl_id = pt.id
                                WHERE hd.state = 'done' AND hd.date BETWEEN '{0}' AND '{1}' AND pt.state = 'approve' AND pt.active = True
                            ) tbl1
                                    """.format(start_date, end_date)
        self.env.cr.execute(data_sql2)
        data_res2 = self.env.cr.dictfetchall()
        for res2 in data_res2:
            total_rm_cost = res2['total_rm_cost']

        # ------------------ extra cost
        total_electricity_cost = 0
        total_labour_wages_cost = 0
        total_wages_cost = 0
        total_accessories_cost = 0
        total_packaging_cost = 0
        total_fec_overhead_cost = 0
        data_sql3 = """        
                        SELECT acc.production_extra_cost_category as type, sum(debit-credit) as balance
                        FROM account_move amv
                        JOIN account_move_line amvl ON (amvl.move_id=amv.id)
                        JOIN account_account acc ON (acc.id=amvl.account_id)
                        WHERE amv.state='posted'                
                        AND DATE(amv.date) >= '{0}'
                        AND DATE(amv.date) <= '{1}'
                        AND acc.production_extra_cost_category in ('electricity','labour_wages','wages','accessories','packaging','fec_overhead' )
                        GROUP BY acc.production_extra_cost_category,amvl.account_id
                       """.format(start_date, end_date)
        self.env.cr.execute(data_sql3)
        data_res3 = self.env.cr.dictfetchall()
        for res3 in data_res3:
            type = res3['type']
            if type == 'electricity':
                total_electricity_cost = res3['balance']
            elif type == 'labour_wages':
                total_labour_wages_cost = res3['balance']
            elif type == 'wages':
                total_wages_cost = res3['balance']
            elif type == 'accessories':
                total_accessories_cost = res3['balance']
            elif type == 'packaging':
                total_packaging_cost = res3['balance']
            elif type == 'fec_overhead':
                total_fec_overhead_cost = res3['balance']

        sql_data = {
           'total_rm_cost': total_rm_cost,
           'total_electricity_cost': total_electricity_cost,
           'total_labour_wages_cost': total_labour_wages_cost,
           'total_wages_cost': total_wages_cost,
           'total_accessories_cost': total_accessories_cost,
           'total_packaging_cost': total_packaging_cost,
           'total_fec_overhead_cost': total_fec_overhead_cost
        }
        return sql_data