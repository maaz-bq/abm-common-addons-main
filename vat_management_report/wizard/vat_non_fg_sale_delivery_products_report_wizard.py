# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

"""Products on done outgoing deliveries without a VAT finished-goods tag."""

from collections import defaultdict

from odoo import api, fields, models, _


class VatNonFgSaleDeliveryProductsReportWizard(models.TransientModel):
    _name = 'vat.non.fg.sale.delivery.products.report.wizard'
    _description = 'Non-FG products on sale deliveries'
    _inherit = 'vat.sale.syncstate.grain.report.mixin'

    def _picking_domain(self):
        self.ensure_one()
        date_start, date_end = self._datetime_range()
        domain = [
            ('state', '=', 'done'),
            ('picking_type_id.code', '=', 'outgoing'),
            ('date_done', '>=', fields.Datetime.to_string(date_start)),
            ('date_done', '<=', fields.Datetime.to_string(date_end)),
        ]
        domain.append(('company_id', '=', self.env.company.id))
        return domain

    @api.model
    def _product_tag_labels(self, product):
        tags = product.product_tmpl_id.product_tags_ids
        if not tags:
            return _('(none)')
        return ', '.join(tags.mapped('name'))

    def _collect_non_fg_lines(self, pickings, send_wizard):
        """Return list of dicts, one per move line (non-FG, qty done > 0)."""
        lines = []
        for picking in pickings.sorted(key=lambda p: (p.date_done or '', p.name or '')):
            for move_line in picking.move_line_ids:
                product = move_line.product_id
                if not product or move_line.qty_done <= 0:
                    continue
                if send_wizard._vat_product_is_finished_goods(product):
                    continue
                lines.append({
                    'orderno': picking.name or '',
                    'delivery_date': fields.Datetime.to_string(picking.date_done)
                    if picking.date_done else '',
                    'product_id': product.id,
                    'product_code': send_wizard._vat_sale_product_code_key(move_line),
                    'product_name': product.display_name or '',
                    'product_tags': self._product_tag_labels(product),
                    'quantity': move_line.qty_done,
                    'api_eligible': bool(picking.vat_api_eligible),
                    'api_sent': bool(picking.vat_api_sent),
                    'company_name': (
                        picking.company_id.display_name if picking.company_id else ''
                    ),
                })
        return lines

    def _aggregate_products(self, line_rows):
        """One row per product variant with delivery stats."""
        by_product = defaultdict(lambda: {
            'delivery_ids': set(),
            'total_qty': 0.0,
            'product_code': '',
            'product_name': '',
            'product_tags': '',
        })
        for row in line_rows:
            pid = row['product_id']
            bucket = by_product[pid]
            bucket['product_code'] = row['product_code']
            bucket['product_name'] = row['product_name']
            bucket['product_tags'] = row['product_tags']
            bucket['total_qty'] += row['quantity']
            if row['orderno']:
                bucket['delivery_ids'].add(row['orderno'])
        products = []
        for pid, bucket in sorted(by_product.items(), key=lambda item: item[1]['product_code'] or ''):
            products.append({
                'product_id': pid,
                'product_code': bucket['product_code'],
                'product_name': bucket['product_name'],
                'product_tags': bucket['product_tags'],
                'delivery_count': len(bucket['delivery_ids']),
                'total_qty': bucket['total_qty'],
            })
        return products

    def build_report_payload(self):
        self.ensure_one()
        pickings = self.env['stock.picking'].search(self._picking_domain())
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        details = self._collect_non_fg_lines(pickings, send_wizard)
        products = self._aggregate_products(details)
        return {
            'date_from': fields.Date.to_string(self.date_from),
            'date_to': fields.Date.to_string(self.date_to),
            'generated_at': fields.Datetime.to_string(
                fields.Datetime.context_timestamp(self, fields.Datetime.now()),
            ),
            'company_name': self.env.company.display_name,
            'overview': {
                'product_count': len(products),
                'delivery_line_count': len(details),
                'delivery_count': len({row['orderno'] for row in details if row['orderno']}),
                'total_qty': sum(row['quantity'] for row in details),
            },
            'products': products,
            'details': details,
        }

    def action_print_xlsx(self):
        self.ensure_one()
        return self.env.ref(
            'vat_management_report.action_vat_non_fg_sale_delivery_products_xlsx',
        ).report_action(self)