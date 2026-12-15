from collections import defaultdict
from datetime import datetime, time

import base64
from io import BytesIO

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

try:
    from odoo.tools.misc import xlsxwriter
except ImportError:
    from odoo.addons.helper import xlsxwriter


class ProductWisePurchaseReportWizard(models.TransientModel):
    _name = 'product.wise.purchase.report.wizard'
    _description = 'Product Wise Purchase Report Wizard'

    file_data = fields.Binary(string='Product Wise Purchase Report')
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(
        string='End Date', required=True, default=fields.Date.context_today)
    po_type = fields.Selection([
        ('local', 'Local'),
        ('foreign', 'Foreign'),
    ], string='Purchase Type')
    category_id = fields.Many2one('product.category', string='Product Category')
    product_ids = fields.Many2many(
        'product.product', string='Products',
        help='If set, all lines from purchase orders containing these products are included.')
    last_purchase = fields.Boolean(
        string='Last Purchase Only',
        help='Within the date range, show only the most recent purchase line per product.')

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.start_date > rec.end_date:
                raise ValidationError(_('Start date cannot be greater than the end date.'))

    @api.onchange('category_id')
    def _onchange_category_id(self):
        domain = [('purchase_ok', '=', True), ('state', '=', 'approve')]
        if self.category_id:
            domain.append(
                ('product_tmpl_id.categ_id', 'child_of', self.category_id.id))
        return {'domain': {'product_ids': domain}}

    def _date_bounds(self):
        start_dt = datetime.combine(self.start_date, time.min)
        end_dt = datetime.combine(self.end_date, time.max)
        return start_dt, end_dt

    def _line_other_cost(self, line):
        return (line.total_unit_price or 0.0) - (line.price_unit or 0.0)

    def _line_to_row(self, line):
        order = line.order_id
        po_type = order.po_type or 'local'
        po_type_label = dict(order._fields['po_type'].selection).get(
            po_type, po_type)
        return {
            'date': fields.Date.to_date(order.date_order),
            'po_number': order.name,
            'product_name': line.product_id.display_name,
            'quantity': line.product_qty,
            'vendor': order.partner_id.name or '',
            'type': po_type_label,
            'unit_cost': line.price_unit,
            'other_cost': self._line_other_cost(line),
            'total_cost': line.total_unit_price or 0.0,
        }

    def _get_report_lines(self):
        self.ensure_one()
        start_dt, end_dt = self._date_bounds()

        po_domain = [
            ('state', 'in', ('purchase', 'done')),
            ('date_order', '>=', start_dt),
            ('date_order', '<=', end_dt),
        ]
        if self.po_type:
            po_domain.append(('po_type', '=', self.po_type))

        purchase_orders = self.env['purchase.order'].search(
            po_domain, order='date_order desc')
        if not purchase_orders:
            return []

        line_domain = [
            ('order_id', 'in', purchase_orders.ids),
            ('display_type', '=', False),
            ('product_id', '!=', False),
        ]
        if self.category_id:
            line_domain.append(
                ('product_id.product_tmpl_id.categ_id', 'child_of', self.category_id.id))

        # Sort in Python: search() cannot use order on related fields (e.g. order_id.date_order).
        lines = self.env['purchase.order.line'].search(line_domain)

        if self.product_ids:
            orders_with_product = lines.filtered(
                lambda l: l.product_id in self.product_ids
            ).mapped('order_id')
            lines = lines.filtered(lambda l: l.order_id in orders_with_product)

        if self.last_purchase:
            by_product = defaultdict(list)
            for line in lines:
                by_product[line.product_id.id].append(line)
            selected = self.env['purchase.order.line']
            for product_lines in by_product.values():
                best = max(
                    product_lines,
                    key=lambda l: (l.order_id.date_order, l.id),
                )
                selected |= best
            lines = selected
            if self.product_ids:
                lines = lines.filtered(
                    lambda l: l.product_id in self.product_ids)

        rows = [self._line_to_row(line) for line in lines]
        rows.sort(key=lambda r: (r['date'], r['product_name'], r['po_number']))
        return rows

    def _report_payload(self):
        rows = self._get_report_lines()
        categ_name = self.category_id.display_name if self.category_id else ''
        po_type_label = (
            dict(self._fields['po_type'].selection).get(self.po_type, 'All')
            if self.po_type else 'All'
        )
        products_label = ', '.join(self.product_ids.mapped('display_name'))
        return {
            'model': self._name,
            'form': self.read()[0],
            'csr': rows,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'categ_name': categ_name,
            'po_type_label': po_type_label,
            'products_label': products_label,
            'last_purchase': self.last_purchase,
        }

    def product_wise_purchase_report_pdf(self):
        data = self._report_payload()
        return self.env.ref(
            'custom_purchase_report.product_wise_purchase_report_tmpl'
        ).with_context(landscape=True).report_action(self, data=data)

    def product_wise_purchase_report_excel(self):
        data = self._report_payload()
        start_label = datetime.strptime(
            str(data['start_date']), '%Y-%m-%d').strftime('%d-%b-%Y')
        end_label = datetime.strptime(
            str(data['end_date']), '%Y-%m-%d').strftime('%d-%b-%Y')
        file_name = 'Product Wise Purchase Report (%s - %s).xlsx' % (
            start_label, end_label)

        file_pointer = BytesIO()
        workbook = xlsxwriter.Workbook(file_pointer)

        format_title = workbook.add_format(
            {'font_size': 14, 'align': 'vcenter', 'bold': True, 'border': 1})
        format_title.set_align('center')
        format_header = workbook.add_format(
            {'font_size': 10, 'align': 'vcenter', 'bold': True, 'border': 1})
        format_left = workbook.add_format({'font_size': 10, 'border': 1})
        format_center = workbook.add_format({'font_size': 10, 'border': 1})
        format_center.set_align('center')
        format_right = workbook.add_format({'font_size': 10, 'border': 1})
        format_right.set_align('right')
        format_header.set_align('center')

        sheet = workbook.add_worksheet('Product Wise Purchase')
        sheet.merge_range(
            0, 0, 1, 9,
            'Product Wise Purchase Report (%s - %s)' % (start_label, end_label),
            format_title,
        )
        sheet.write(2, 0, 'Purchase Type: %s' % data['po_type_label'], format_left)
        sheet.write(
            2, 3, 'Category: %s' % (data['categ_name'] or 'All'), format_left)
        sheet.write(
            2, 6,
            'Last purchase only: %s' % ('Yes' if data['last_purchase'] else 'No'),
            format_left,
        )
        if data['products_label']:
            sheet.merge_range(
                3, 0, 3, 9, 'Products: %s' % data['products_label'], format_left)

        headers = [
            'Date', 'PO Number', 'Product Name', 'Quantity', 'Vendor',
            'Type', 'Unit Cost', 'Other Cost', 'Total Cost',
        ]
        row = 5
        for col, title in enumerate(headers):
            sheet.write(row, col, title, format_header)
        row += 1

        for rec in data['csr']:
            sheet.write(
                row, 0,
                datetime.strptime(str(rec['date']), '%Y-%m-%d').strftime('%d-%b-%Y'),
                format_center,
            )
            sheet.write(row, 1, rec['po_number'], format_left)
            sheet.write(row, 2, rec['product_name'], format_left)
            sheet.write(row, 3, rec['quantity'], format_right)
            sheet.write(row, 4, rec['vendor'], format_left)
            sheet.write(row, 5, rec['type'], format_center)
            sheet.write(row, 6, rec['unit_cost'], format_right)
            sheet.write(row, 7, rec['other_cost'], format_right)
            sheet.write(row, 8, rec['total_cost'], format_right)
            row += 1

        workbook.close()
        file_pointer.seek(0)
        self.write({'file_data': base64.encodestring(file_pointer.read())})
        file_pointer.close()

        return {
            'name': 'Product Wise Purchase Report',
            'type': 'ir.actions.act_url',
            'url': (
                '/web/binary/download_document?model=product.wise.purchase.report.wizard'
                '&field=file_data&id=%s&filename=%s' % (self.id, file_name)
            ),
            'target': 'self',
        }