# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipDemoScenarios(FlagshipTestCommon):
    """Covers DEMO_SCENARIOS.md walkthrough for shop-scoped users."""

    def test_cumilla_user_sees_only_own_incoming_transfers(self):
        p_c = self._create_transfer_picking_draft(
            self.shop_cumilla, self.product_storable, 5,
        )
        p_c.action_confirm()
        p_c.write({'origin': 'FLAGSHIP-DEMO-INCOMING'})
        self._create_transfer_picking_draft(
            self.shop_banani, self.product_storable, 2,
        ).action_confirm()
        visible = self.env['stock.picking'].with_user(self.user_cumilla).search([
            ('flagship_role', '=', 'transfer'),
        ])
        self.assertIn(p_c, visible)
        self.assertFalse(
            visible.filtered(lambda p: p.flagship_shop_id == self.shop_banani),
        )

    def test_banani_user_cannot_read_cumilla_picking(self):
        p_c = self._create_transfer_picking_draft(
            self.shop_cumilla, self.product_storable, 1,
        )
        p_c.action_confirm()
        with self.assertRaises(AccessError):
            p_c.with_user(self.user_banani).read(['name'])

    def test_shop_user_partner_onchange_keeps_shop_pricelist(self):
        global_pl = self.env['product.pricelist'].sudo().search([
            ('flagship_shop_id', '=', False),
        ], limit=1)
        self.assertTrue(global_pl, 'Need a global pricelist to reproduce partner onchange')
        partner = self.env['res.partner'].sudo().create({
            'name': 'Flagship SO Test Customer',
            'customer_rank': 1,
            'property_product_pricelist': global_pl.id,
        })
        order = self.env['sale.order'].with_user(self.user_cumilla).new({
            'partner_id': partner.id,
        })
        order.onchange_partner_id()
        self.assertEqual(order.pricelist_id, self.shop_cumilla.pricelist_id)

    def test_cumilla_user_confirms_sale_order(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 10)
        self.shop_cumilla.sudo().write({
            'default_partner_id': self.partner_customer.id,
            'auto_validate_delivery': False,
        })
        order = self.env['sale.order'].sudo().create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 2,
                'price_unit': 100,
            })],
        })
        order.with_user(self.user_cumilla).action_confirm()
        self.assertIn(order.state, ('sale', 'done'))

    def test_banani_user_cannot_read_cumilla_sale_order(self):
        self.shop_cumilla.sudo().write({'default_partner_id': self.partner_customer.id})
        order = self.env['sale.order'].sudo().create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 50,
            })],
        })
        with self.assertRaises(AccessError):
            order.with_user(self.user_banani).read(['name'])

    def test_multi_shop_user_sees_both_shop_orders(self):
        self.shop_banani.sudo().write({'default_partner_id': self.partner_customer.id})
        self.shop_cumilla.sudo().write({'default_partner_id': self.partner_customer.id})
        o1 = self.env['sale.order'].sudo().create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 10,
            })],
        })
        o2 = self.env['sale.order'].sudo().create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_banani.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 10,
            })],
        })
        found = self.env['sale.order'].with_user(self.user_both).search([
            ('id', 'in', [o1.id, o2.id]),
        ])
        self.assertEqual(len(found), 2)

    def test_noshop_user_sees_no_flagship_pickings(self):
        self._create_transfer_picking_draft(
            self.shop_cumilla, self.product_storable, 1,
        ).action_confirm()
        found = self.env['stock.picking'].with_user(self.user_none).search([
            ('flagship_shop_id', '!=', False),
        ])
        self.assertFalse(found)