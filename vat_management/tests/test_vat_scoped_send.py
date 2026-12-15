# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatScopedSend(TransactionCase):

    def setUp(self):
        super().setUp()
        self.vat_manager = self.env.ref('base.user_admin')
        self.vat_manager.groups_id = [(4, self.env.ref('vat_management.group_vat_manager').id)]
        self.picking = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'outgoing'),
            ('state', '=', 'done'),
            ('move_lines.sale_line_id', '!=', False),
        ], limit=1)

    def _picking_as_manager(self):
        return self.env['stock.picking'].browse(self.picking.id).with_user(self.vat_manager)

    def test_sale_move_lines_from_picking(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self._picking_as_manager()
        picking.vat_api_eligible = True
        lines = picking._vat_sale_move_lines()
        self.assertTrue(lines)
        self.assertTrue(all(line.qty_done > 0 for line in lines))

    def test_closure_from_pickings(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self._picking_as_manager()
        picking.vat_api_eligible = True
        closure = self.env['vat.sync.scope'].closure_from_pickings(picking)
        self.assertIn(picking.id, closure['picking_ids'])
        self.assertTrue(closure['stock.move.line'])
        self.assertTrue(closure['product.product'])
        self.assertTrue(closure['res.partner'])
        self.assertTrue(closure['uom.uom'])

    def test_prepare_sale_row_uses_delivery_mapping(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self._picking_as_manager()
        picking.vat_api_eligible = True
        move_line = picking._vat_sale_move_lines()[:1]
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        if not wizard._product_vat_code(move_line.product_id):
            self.skipTest('Product has no usable product_code.')
        row = wizard._prepare_sale_row(move_line)
        self.assertEqual(row['ORDERNO'], picking.name)
        self.assertIn('DELIVERYDATE', row)
        self.assertNotIn('INVOICE_NO', row)
        self.assertEqual(row['SALESINFOID'], 0)
        expected_type = 4
        if picking.sale_id and picking.sale_id.vat_sales_type_id:
            expected_type = int(picking.sale_id.vat_sales_type_id)
        self.assertEqual(row['SALES_TYPEID'], expected_type)

    def test_enqueue_creates_scoped_run(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self._picking_as_manager()
        picking.vat_api_eligible = True
        with patch.object(
            type(self.env['vat.sync.scoped.run']),
            'with_delay',
        ) as delay_mock:
            delayable = delay_mock.return_value
            run = self.env['vat.sync.scoped.run'].enqueue_from_pickings(picking)
            self.assertTrue(run.sale_line_count)
            delay_mock.assert_called_once()
            delayable._job_scoped_send.assert_called_once()

    def test_closure_requires_eligible_picking(self):
        if not self.picking:
            self.skipTest('No done outgoing delivery with sale lines in database.')
        picking = self._picking_as_manager()
        picking.vat_api_eligible = False
        with self.assertRaises(UserError):
            self.env['vat.sync.scope'].closure_from_pickings(picking)
