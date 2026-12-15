# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management_report')
class TestVatNonFgSaleDeliveryProducts(TransactionCase):

    def test_non_fg_products_excluded_from_fg_tagged(self):
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        picking = self.env['stock.picking'].search([
            ('state', '=', 'done'),
            ('picking_type_id.code', '=', 'outgoing'),
            ('move_line_ids.qty_done', '>', 0),
        ], limit=1)
        if not picking or not picking.date_done:
            self.skipTest('No done outgoing delivery.')
        non_fg_line = picking.move_line_ids.filtered(
            lambda line: line.qty_done > 0
            and line.product_id
            and not send_wizard._vat_product_is_finished_goods(line.product_id)
        )[:1]
        if not non_fg_line:
            self.skipTest('No non-FG product on a done outgoing delivery.')
        wizard = self.env['vat.non.fg.sale.delivery.products.report.wizard'].create({
            'date_from': picking.date_done.date(),
            'date_to': picking.date_done.date(),
        })
        payload = wizard.build_report_payload()
        self.assertIn('products', payload)
        self.assertIn('details', payload)
        product_ids = {row['product_id'] for row in payload['products']}
        self.assertIn(non_fg_line.product_id.id, product_ids)
        fg_only = picking.move_line_ids.filtered(
            lambda line: line.qty_done > 0
            and line.product_id
            and send_wizard._vat_product_is_finished_goods(line.product_id)
        )
        for fg_line in fg_only:
            self.assertNotIn(fg_line.product_id.id, product_ids)