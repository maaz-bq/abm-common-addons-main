# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipSaleUiAccess(FlagshipTestCommon):

    def test_shop_user_opens_sale_order_form(self):
        order = self.env['sale.order'].sudo().create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 1,
                'price_unit': 10,
            })],
        })
        rec = order.with_user(self.user_cumilla)
        data = rec.read(['name', 'partner_id', 'order_line', 'pricelist_id', 'shop_id'])
        self.assertTrue(data)
        if 'service.schedule' in self.env:
            self.env['service.schedule'].with_user(self.user_cumilla).search([], limit=1)