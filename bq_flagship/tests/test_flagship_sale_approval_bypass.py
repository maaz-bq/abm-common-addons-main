# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipSaleApprovalBypass(FlagshipTestCommon):

    def test_flagship_confirm_bypasses_approval_pipeline(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 10)
        self.shop_cumilla.sudo().write({'auto_validate_delivery': False})
        partner = self.partner_customer
        SaleOrder = self.env['sale.order'].with_user(self.user_cumilla)
        order = SaleOrder.create({
            'partner_id': partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 50,
            })],
        })
        self.assertTrue(order.can_flagship_confirm_sale)
        order.action_flagship_confirm_sale()
        self.assertTrue(order.flagship_approval_bypassed)
        self.assertEqual(order.flagship_approval_bypass_user_id, self.user_cumilla)
        self.assertEqual(order.sale_payment_method, 'cash')
        self.assertIn(order.state, ('sale', 'done'))
        self.assertFalse(order.can_rsm_approve)

    def test_direct_confirm_blocked_for_flagship_shop_user(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 10)
        partner = self.partner_customer
        SaleOrder = self.env['sale.order'].with_user(self.user_cumilla)
        order = SaleOrder.create({
            'partner_id': partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 50,
            })],
        })
        with self.assertRaises(UserError):
            order.action_confirm()