# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management_report')
class TestVatEligibleSalePreview(TransactionCase):

    def test_preview_matches_sale_row_aggregation(self):
        picking = self.env['stock.picking'].search([
            ('vat_api_eligible', '=', True),
            ('picking_type_code', '=', 'outgoing'),
            ('state', '=', 'done'),
            ('move_line_ids.qty_done', '>', 0),
        ], limit=1)
        if not picking or not picking.date_done:
            self.skipTest('No VAT-eligible done outgoing delivery.')
        send_wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        lines = picking.move_line_ids.filtered(
            lambda line: line.qty_done > 0
            and line.product_id
            and send_wizard._vat_product_is_finished_goods(line.product_id)
        )
        if not lines:
            self.skipTest('No FG qty lines on eligible delivery.')
        api_rows = send_wizard._prepare_sale_rows_from_move_lines(lines)
        if not api_rows:
            self.skipTest('No SALESINFO rows from delivery lines.')
        report_wizard = self.env['vat.eligible.sale.preview.report.wizard'].create({
            'date_from': picking.date_done.date(),
            'date_to': picking.date_done.date(),
        })
        payload = report_wizard.build_report_payload()
        preview_for_picking = [
            row for row in payload['details'] if row['orderno'] == picking.name
        ]
        self.assertEqual(len(preview_for_picking), len(api_rows))
        api_by_code = {row['PRODUCT_CODE']: row for row in api_rows}
        for preview in preview_for_picking:
            api_row = api_by_code.get(preview['product_code'])
            self.assertTrue(api_row, preview['product_code'])
            self.assertEqual(preview['quantity'], api_row['PRODUCT_QTY'])
            self.assertEqual(preview['list_price'], api_row['UNIT_PRICE'])
            partner = picking.partner_id.commercial_partner_id
            if partner.mobile_customer_type:
                labels = report_wizard._mobile_customer_type_labels()
                self.assertEqual(
                    preview['mobile_customer_type'],
                    labels.get(partner.mobile_customer_type, partner.mobile_customer_type),
                )
