from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import datetime

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO


class StockMovementSummaryWizard(models.TransientModel):
    _name = "stock.movement.summary.wizard"
    _description = "Stock Movement Summary"

    file_data = fields.Binary('Stock Movement Summary Report')
    company_ids = fields.Many2many('res.company', string='Companies')
    location_ids = fields.Many2many('stock.location', string='Locations', domain=[('usage', '=', 'internal'), ('state', '=', 'done')])
    start_date = fields.Date('Start Period', required=True)
    end_date = fields.Date('End Period', required=True)
    category_ids = fields.Many2many('product.category', string="Categories")
    product_ids = fields.Many2many('product.product', string="Products", domain=[('state', '=', 'approve')])

    @api.onchange('company_ids')
    def _onchange_company_ids(self):
        companies = []
        company_obj = self.env['res.company'].search([])
        for rec in company_obj:
            companies.append(rec.id)
        return {'value': {'company_ids': companies}}

    @api.onchange('category_ids')
    def onchange_category_ids(self):
        if self.category_ids:
            return {'domain': {'product_ids': [('categ_id', 'child_of', self.category_ids.ids)]}}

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
        company_ids = tuple(self.company_ids.ids)
        category_ids = tuple(self.category_ids.ids)
        product_ids = tuple(self.product_ids.ids)
        location_ids = tuple(self.location_ids.ids)

        file_name = "Stock Movement Summary Report (%s - %s).xlsx" % (start_date, end_date)
        file_pointer = BytesIO()

        # get data from sql
        data = data = self.stock_movement_summary_sql(start_date, end_date, company_ids, category_ids, product_ids, location_ids)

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

        sheet = workbook.add_worksheet('Stock Movement Summary Report')


        sheet.merge_range(0, 0, 1, 5, 'Stock Movement Summary Report ({0} - {1})'.format(start_date, end_date), format0)

        sheet.write(2, 0, 'Category Name', format1)
        sheet.write(2, 1, 'Product Name', format1)
        sheet.write(2, 2, 'Opening', format2)
        sheet.write(2, 3, 'Total IN', format2)
        sheet.write(2, 4, 'Total OUT', format2)
        sheet.write(2, 5, 'Closing', format2)

        total_op = 0
        total_cum_in = 0
        total_cum_out = 0
        total_close = 0

        row = 3
        col = 0

        for rec in data['csr']:
            sheet.write(row, col, rec['categ_name'], format3)
            sheet.write(row, col + 1, rec['product_name'], format3)
            sheet.write(row, col + 2, '{0:,.3f}'.format(rec['opening']), format4)
            total_op = total_op + rec['opening']
            sheet.write(row, col + 3, '{0:,.3f}'.format(rec['total_in']), format4)
            total_cum_in = total_cum_in + rec['total_in']
            sheet.write(row, col + 4, '{0:,.3f}'.format(rec['total_out']), format4)
            total_cum_out = total_cum_out + rec['total_out']
            sheet.write(row, col + 5, '{0:,.3f}'.format(rec['opening'] + (rec['total_in'] - rec['total_out'])), format4)
            total_close = total_close + rec['opening'] + (rec['total_in'] - rec['total_out'])

            row = row + 1

        final_row = row
        final_col = 0
        sheet.merge_range(final_row, final_col, final_row, final_col + 1, 'Total', format5)
        sheet.write(final_row, final_col + 2, '{0:,.3f}'.format(total_op), format5)
        sheet.write(final_row, final_col + 3, '{0:,.3f}'.format(total_cum_in), format5)
        sheet.write(final_row, final_col + 4, '{0:,.3f}'.format(total_cum_out), format5)
        sheet.write(final_row, final_col + 5, '{0:,.3f}'.format(total_close), format5)

        workbook.close()
        file_pointer.seek(0)
        file_data = base64.encodestring(file_pointer.read())
        self.write({'file_data': file_data})
        file_pointer.close()

        return {
            'name': 'Stock Movement Summary Report',
            'type': 'ir.actions.act_url',
            'url': '/web/binary/download_document?model=stock.movement.summary.wizard&field=file_data&id=%s&filename=%s' % (
                self.id, file_name),
            'target': 'self',
        }

    def stock_movement_summary_pdf(self):
        date = self.date_constrains(self.start_date, self.end_date)
        start_date = date[0]
        end_date = date[1]
        company_ids = tuple(self.company_ids.ids)
        category_ids = tuple(self.category_ids.ids)
        product_ids = tuple(self.product_ids.ids)
        location_ids = tuple(self.location_ids.ids)

        # get data from sql
        data = self.stock_movement_summary_sql(start_date, end_date, company_ids, category_ids, product_ids, location_ids)

        return self.env.ref(
            'custom_advance_inventory_reports.stock_movement_summary_tmpl').with_context(landscape=True).report_action(self, data=data)

    def stock_movement_summary_sql(self, start_date, end_date, company_ids, category_ids, product_ids, location_ids):

        startDateFilter = ""
        companyFilter = ""
        productFilter = ""
        categoryFilter = ""
        locationFilter1 = ""
        locationFilter2 = ""

        loc_ids = tuple(self.env['stock.location'].search([('usage', '=', 'internal'), ('state', '=', 'done')]).ids)

        if start_date:
            startDateFilter = "%s" % start_date

        if len(company_ids) > 1:
            companyFilter = "AND sm.company_id IN {0}".format(company_ids)
        elif len(company_ids) == 1:
            companyFilter = "AND sm.company_id = %s" % company_ids[0]
        else:
            pass

        if len(category_ids) > 1:
            categoryFilter = "AND pt.categ_id IN {0}".format(category_ids)
        elif len(category_ids) == 1:
            categoryFilter = "AND pt.categ_id = %s" % category_ids[0]
        else:
            pass

        if len(product_ids) > 1:
            productFilter = "AND sm.product_id IN {0}".format(product_ids)
        elif len(product_ids) == 1:
            productFilter = "AND sm.product_id = %s" % product_ids[0]
        else:
            pass

        if len(location_ids) > 1:
            locationFilter1 = "sm.location_dest_id IN {0}".format(location_ids)
            locationFilter2 = "sm.location_id IN {0}".format(location_ids)
        elif len(location_ids) == 1:
            locationFilter1 = "sm.location_dest_id = %s" % location_ids[0]
            locationFilter2 = "sm.location_id = %s" % location_ids[0]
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
                    SELECT categ_id, product_id, SUM(opening) AS opening, SUM(total_in) AS total_in, SUM(total_out) AS total_out
                    FROM(
	                    SELECT categ_id, product_id, (op_total_in - op_total_out) AS opening, 0 AS total_in, 0 AS total_out
                        FROM(
                            SELECT pt.categ_id, sm.product_id,
                            COALESCE(SUM(CASE
                                WHEN {2} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS op_total_in,
                            COALESCE(SUM(CASE
                                WHEN {3} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS op_total_out
                            FROM stock_move sm
                            JOIN product_product pp ON pp.id = sm.product_id
                            JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            JOIN stock_location sl ON sl.id = sm.location_id
                            WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                            AND DATE(date) < '{0}'
                            {4} {5} {6}
                            GROUP BY pt.categ_id, sm.product_id
                            ORDER BY pt.categ_id, sm.product_id
                        ) tbl1
                        
                        UNION ALL
                        
                        SELECT categ_id, product_id, 0 AS opening, total_in, total_out
                        FROM(
                            SELECT pt.categ_id, sm.product_id,
                            COALESCE(SUM(CASE
                                WHEN {2} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS total_in,
                            COALESCE(SUM(CASE
                                WHEN {3} THEN COALESCE(product_uom_qty, 0) ELSE 0
                            END), 0) AS total_out
                            FROM stock_move sm
                            JOIN product_product pp ON pp.id = sm.product_id
                            JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            JOIN stock_location sl ON sl.id = sm.location_id
                            WHERE sm.state = 'done' AND pt.state = 'approve' AND pt.active = True
                            AND DATE(date) BETWEEN '{0}' AND '{1}'
                            {4} {5} {6}
                            GROUP BY pt.categ_id, sm.product_id
                            ORDER BY pt.categ_id, sm.product_id
                        ) tbl2
                    ) tbl3
                    GROUP BY tbl3.categ_id, tbl3.product_id
                    ORDER BY tbl3.categ_id, tbl3.product_id
                    """.format(startDateFilter, end_date, locationFilter1, locationFilter2, companyFilter, categoryFilter, productFilter)
        self.env.cr.execute(data_sql)
        data_list = self.env.cr.dictfetchall()

        master_list = []

        for rec in data_list:
            vals = {
                'categ_name': self.env['product.category'].browse(rec['categ_id']).name,
                'product_name': self.env['product.product'].browse(rec['product_id']).display_name,
                'opening': rec['opening'],
                'total_in': rec['total_in'],
                'total_out': rec['total_out']
            }
            master_list.append(vals)

        data = {
            'model': 'stock.movement.summary.wizard',
            'form': self.read()[0],
            'csr': master_list,
            'start_date': start_date,
            'end_date': end_date,
        }

        return data