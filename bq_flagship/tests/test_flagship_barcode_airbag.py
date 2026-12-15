# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipBarcodeAirbag(FlagshipTestCommon):

    def _done_flagship_sale_picking(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 5)
        partner = self.partner_customer
        self.shop_cumilla.sudo().write({'default_partner_id': partner.id})
        order = self.env['sale.order'].sudo().create({
            'partner_id': partner.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 100,
            })],
        })
        order.action_confirm()
        picking = order.picking_ids[:1]
        self.assertTrue(picking)
        picking.sudo().action_assign()
        for move in picking.move_lines:
            move.sudo().quantity_done = move.product_uom_qty
        picking.sudo().button_validate()
        self.assertEqual(picking.state, 'done')
        return picking

    def test_barcode_scan_blocked_after_validate(self):
        picking = self._done_flagship_sale_picking()
        rec = picking.with_user(self.user_cumilla)
        with self.assertRaises(UserError):
            rec.on_barcode_scanned('dummy-barcode')

    def test_move_line_scan_write_blocked_after_validate(self):
        picking = self._done_flagship_sale_picking()
        line = picking.move_line_ids[:1]
        self.assertTrue(line)
        with self.assertRaises(UserError):
            line.with_user(self.user_cumilla).write({'qty_done': 0})

    def test_flagship_admin_can_open_barcode_action(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 5)
        self.shop_cumilla.sudo().write({'auto_validate_delivery': False})
        order = self.env['sale.order'].sudo().create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 100,
            })],
        })
        order.action_confirm()
        picking = order.picking_ids[:1]
        self.assertTrue(picking)
        admin = self.env['res.users'].sudo().create({
            'name': 'Flagship admin scan',
            'login': 'flagship_admin_scan_%s' % self.shop_cumilla.code,
            'email': 'flagship_admin_scan@test.local',
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.company.ids)],
            'groups_id': [(6, 0, [self.group_admin.id])],
        })
        action = picking.with_user(admin).action_flagship_open_barcode()
        self.assertIn(action.get('type'), ('ir.actions.client', 'ir.actions.act_window'))