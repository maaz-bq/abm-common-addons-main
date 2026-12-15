from collections import defaultdict

from odoo import fields, models, _
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter

import base64
from io import BytesIO

import pytz


class StockValuationCsrBsReportWizard(models.TransientModel):
    _name = 'stock.valuation.csr.bs.report.wizard'
    _description = 'Stock Valuation CSR vs BS Report'

    file_data = fields.Binary('CSR vs BS Report')
    category_id = fields.Many2many(
        'product.category',
        string='Product Category',
        help='Leave empty for all categories.',
    )

    def _has_cost_access(self):
        return self.env.user.has_group('product_cost_security.group_product_cost')

    def _report_generated_dhaka_str(self):
        """Current date/time in Asia/Dhaka (Bangladesh), from Odoo UTC now."""
        utc_naive = fields.Datetime.from_string(fields.Datetime.now())
        dhaka = pytz.timezone('Asia/Dhaka')
        local_dt = pytz.utc.localize(utc_naive, is_dst=False).astimezone(dhaka)
        return local_dt.strftime('%d-%m-%Y %H:%M:%S')

    def _product_filter_ids(self):
        """Same product domain as current stock report (product-wise, defaults)."""
        product_domain = [('state', '=', 'approve')]
        if self.category_id:
            product_domain.append(('product_tmpl_id.categ_id', 'child_of', self.category_id.ids))
        return tuple(self.env['product.product'].search(product_domain).ids)

    def _fetch_product_wise_quant_rows(self, product_ids):
        if not product_ids:
            raise ValidationError(_('No product(s) available.'))

        if len(product_ids) > 1:
            product_filter = "AND sq.product_id IN {0}".format(product_ids)
        else:
            product_filter = "AND sq.product_id = {0}".format(product_ids[0])

        product_summary_sql = """
            SELECT main_tbl.categ_id, main_tbl.product_id, pc.name AS categ_name,
                   COALESCE(SUM(quantity), 0) AS quantity,
                   COALESCE(SUM(total_cost_rate), 0) AS total_cost_rate
            FROM (
                SELECT pt.categ_id, sq.product_id, COALESCE(SUM(sq.quantity), 0) AS quantity,
                       COALESCE(SUM(sq.total_cost_rate), 0) AS total_cost_rate
                FROM stock_quant sq
                LEFT JOIN product_product pp ON pp.id = sq.product_id
                LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                LEFT JOIN stock_location sl ON sl.id = sq.location_id
                WHERE sl.usage = 'internal' AND sl.active = 'True' AND sl.state = 'done'
                    AND pp.active = 'True' AND pt.state = 'approve' AND sq.quantity > 0
                    {0}
                GROUP BY sq.product_id, pt.categ_id
            ) main_tbl
            LEFT JOIN product_category pc ON pc.id = main_tbl.categ_id
            GROUP BY main_tbl.categ_id, main_tbl.product_id, pc.name
            ORDER BY pc.name, main_tbl.product_id
        """.format(product_filter)
        self.env.cr.execute(product_summary_sql)
        return self.env.cr.dictfetchall()

    def _csr_by_category(self, quant_rows):
        """Product-wise total cost (CSR) aggregated per product category."""
        csr_by_categ = defaultdict(float)
        show_cost = self._has_cost_access()
        Product = self.env['product.product']

        for row in quant_rows:
            product = Product.browse(row['product_id'])
            if not show_cost:
                csr_by_categ[row['categ_id']] += 0.0
                continue
            cost = product.standard_price
            t_p = row['quantity'] * cost
            t_c = t_p + row['total_cost_rate']
            csr_by_categ[row['categ_id']] += t_c
        return csr_by_categ

    def _category_ids_for_report(self, csr_by_categ):
        Category = self.env['product.category']
        if self.category_id:
            scoped = Category.search([('id', 'child_of', self.category_id.ids)])
            scoped_ids = set(scoped.ids)
        else:
            scoped_ids = set(csr_by_categ.keys())

        category_ids = set(csr_by_categ.keys()) & scoped_ids if self.category_id else set(csr_by_categ.keys())

        if self.category_id:
            for categ in scoped:
                if categ.property_stock_valuation_account_id:
                    category_ids.add(categ.id)
        return category_ids

    def _report_lines(self):
        product_ids = self._product_filter_ids()
        quant_rows = self._fetch_product_wise_quant_rows(product_ids)
        csr_by_categ = self._csr_by_category(quant_rows)
        category_ids = self._category_ids_for_report(csr_by_categ)
        Category = self.env['product.category']
        lines = []

        for categ in Category.browse(list(category_ids)).sorted('name'):
            csr = csr_by_categ.get(categ.id, 0.0)
            account = categ.property_stock_valuation_account_id
            bs = account.total_balance if account else 0.0
            if not self.category_id and not csr and not bs:
                continue
            lines.append({
                'category_name': categ.name,
                'csr': csr,
                'bs': bs,
                'variance': csr - bs,
            })
        return lines

    def action_download_excel(self):
        lines = self._report_lines()
        if not lines:
            raise ValidationError(_('No data available for the selected category filter.'))

        file_name = 'CSR - BS Report.xlsx'
        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)
        sheet = workbook.add_worksheet('CSR - BS')

        format_company = workbook.add_format({'font_size': 12, 'bold': True})
        format_meta = workbook.add_format({'font_size': 10})
        format_header = workbook.add_format({'font_size': 10, 'bold': True, 'border': 1})
        format_text = workbook.add_format({'font_size': 10, 'border': 1})
        format_num = workbook.add_format({'font_size': 10, 'border': 1, 'num_format': '#,##0.00'})

        company_name = self.env.company.name or ''
        generated_at = self._report_generated_dhaka_str()
        sheet.write(0, 0, company_name, format_company)
        sheet.merge_range(
            1, 0, 1, 3,
            _('Report Generated: %s (Bangladesh Time)') % generated_at,
            format_meta,
        )
        sheet.write(2, 0, 'Category', format_header)
        sheet.write(2, 1, 'CSR', format_header)
        sheet.write(2, 2, 'BS', format_header)
        sheet.write(2, 3, 'CSR - BS', format_header)

        row = 3
        for line in lines:
            sheet.write(row, 0, line['category_name'], format_text)
            sheet.write(row, 1, line['csr'], format_num)
            sheet.write(row, 2, line['bs'], format_num)
            sheet.write(row, 3, line['variance'], format_num)
            row += 1

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': 'CSR vs BS Report',
            'type': 'ir.actions.act_url',
            'url': (
                '/web/binary/download_document?model=stock.valuation.csr.bs.report.wizard'
                '&field=file_data&id=%s&filename=%s' % (self.id, file_name)
            ),
            'target': 'self',
        }