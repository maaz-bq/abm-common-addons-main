# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Products on done purchase receipts without a VAT finished-goods tag."""

from collections import defaultdict

from odoo import api, fields, models, _


class VatNonFgPurchaseReceiptProductsReportWizard(models.TransientModel):
    _name = 'vat.non.fg.purchase.receipt.products.report.wizard'
    _description = 'Non-FG products on purchase receipts'
    _inherit = 'vat.picking.report.domain.mixin'

    @api.model
    def _product_tag_labels(self, product):
        tags = product.product_tmpl_id.product_tags_ids
        if not tags:
            return _('(none)')
        return ', '.join(tags.mapped('name'))

    def _collect_non_fg_lines(self, pickings, send_wizard):
        lines = []
        for picking in pickings.sorted(key=lambda p: (p.date_done or '', p.name or '')):
            for move_line in picking.move_line_ids:
                product = move_line.product_id
                if not product or move_line.qty_done <= 0:
                    continue
                if send_wizard._vat_product_is_finished_goods(product):
                    continue
                lines.append({
                    'challan_beno': picking.name or '',
                    'receive_date': fields.Datetime.to_string(picking.date_done)
                    if picking.date_done else '',
                    'product_id': product.id,
                    'product_code': self._product_code(product, send_wizard),
                    'product_name': product.display_name or '',
                    'product_tags': self._product_tag_labels(product),
                    'vendor_tax': self._vendor_tax_label(product),
                    'quantity': move_line.qty_done,
                    'api_eligible': bool(picking.vat_api_eligible),
                    'api_sent': bool(picking.vat_api_sent),
                    'company_name': (
                        picking.company_id.display_name if picking.company_id else ''
                    ),
                })
        return lines

    def _aggregate_products(self, line_rows):
        by_product = defaultdict(lambda: {
            'receipt_ids': set(),
            'total_qty': 0.0,
            'product_code': '',
            'product_name': '',
            'product_tags': '',
            'vendor_tax': '',
        })
        for row in line_rows:
            pid = row['product_id']
            bucket = by_product[pid]
            bucket['product_code'] = row['product_code']
            bucket['product_name'] = row['product_name']
            bucket['product_tags'] = row['product_tags']
            bucket['vendor_tax'] = row.get('vendor_tax') or bucket['vendor_tax']
            bucket['total_qty'] += row['quantity']
            if row['challan_beno']:
                bucket['receipt_ids'].add(row['challan_beno'])
        products = []
        for pid, bucket in sorted(
            by_product.items(), key=lambda item: item[1]['product_code'] or '',
        ):
            products.append({
                'product_id': pid,
                'product_code': bucket['product_code'],
                'product_name': bucket['product_name'],
                'product_tags': bucket['product_tags'],
                'vendor_tax': bucket['vendor_tax'],
                'receipt_count': len(bucket['receipt_ids']),
                'total_qty': bucket['total_qty'],
            })
        return products

    def build_report_payload(self):
        self.ensure_one()
        pickings = self.env['stock.picking'].search(self._purchase_receipt_done_domain())
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'purchase'})
        details = self._collect_non_fg_lines(pickings, send_wizard)
        products = self._aggregate_products(details)
        meta = self._payload_meta()
        return {
            **meta,
            'overview': {
                'product_count': len(products),
                'receipt_line_count': len(details),
                'receipt_count': len({
                    row['challan_beno'] for row in details if row['challan_beno']
                }),
                'total_qty': sum(row['quantity'] for row in details),
            },
            'products': products,
            'details': details,
        }

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_non_fg_purchase_receipt_products_xlsx',
        ).report_action(self)
