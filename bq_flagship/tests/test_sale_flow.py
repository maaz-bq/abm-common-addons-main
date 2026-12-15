# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipSaleFlow(FlagshipTestCommon):
    """End-to-end sale order flow for shop-scoped users."""

    def _partner_with_global_pricelist(self):
        global_pl = self.env['product.pricelist'].sudo().search([
            ('flagship_shop_id', '=', False),
        ], limit=1)
        self.assertTrue(global_pl, 'Need a non-flagship pricelist in the database')
        partner = self.env['res.partner'].sudo().create({
            'name': 'Flagship sale flow customer',
            'customer_rank': 1,
            'property_product_pricelist': global_pl.id,
        })
        self.assertEqual(partner.property_product_pricelist, global_pl)
        with self.assertRaises(AccessError):
            global_pl.with_user(self.user_cumilla).read(['name'])
        return partner

    def test_partner_onchange_does_not_read_global_pricelist(self):
        partner = self._partner_with_global_pricelist()
        order = self.env['sale.order'].with_user(self.user_cumilla).new({
            'partner_id': partner.id,
        })
        order.onchange_partner_id()
        self.assertEqual(order.pricelist_id, self.shop_cumilla.pricelist_id)
        self.assertEqual(order.warehouse_id, self.shop_cumilla.warehouse_id)
        order.pricelist_id.with_user(self.user_cumilla).read(['name'])

    def test_shop_user_creates_and_confirms_order(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 15)
        self.shop_cumilla.sudo().write({'auto_validate_delivery': False})
        partner = self.partner_customer
        SaleOrder = self.env['sale.order'].with_user(self.user_cumilla)
        order = SaleOrder.create({
            'partner_id': partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 2,
                'price_unit': 100,
            })],
        })
        self.assertEqual(order.flagship_shop_id, self.shop_cumilla)
        self.assertEqual(order.pricelist_id, self.shop_cumilla.pricelist_id)
        if 'shop_id' in order._fields:
            self.assertEqual(order.shop_id, self.shop_cumilla.location_id)
        order.action_flagship_confirm_sale()
        self.assertTrue(order.flagship_approval_bypassed)
        self.assertIn(order.state, ('sale', 'done'))
        pickings = order.picking_ids.filtered(
            lambda p: p.picking_type_id.flagship_role == 'sale',
        )
        self.assertTrue(pickings)

    def test_admin_flagship_shop_onchange_sets_branch(self):
        admin = self.env['res.users'].sudo().create({
            'name': 'Flagship admin branch test',
            'login': 'flagship_admin_branch_%s' % self.shop_cumilla.code,
            'email': 'flagship_admin_branch@test.local',
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.company.ids)],
            'groups_id': [(6, 0, [self.group_admin.id])],
        })
        partner = self._ensure_flagship_catalog(self.partner_customer, self.product_storable)
        order = self.env['sale.order'].with_user(admin).new({
            'flagship_shop_id': self.shop_cumilla.id,
        })
        order._onchange_flagship_shop_id()
        self.assertEqual(order.warehouse_id, self.shop_cumilla.warehouse_id)
        if 'shop_id' in order._fields:
            self.assertEqual(order.shop_id, self.shop_cumilla.location_id)
        order.partner_id = partner
        order.onchange_partner_id()
        self.assertEqual(order.flagship_shop_id, self.shop_cumilla)
        self.assertEqual(order.pricelist_id, self.shop_cumilla.pricelist_id)