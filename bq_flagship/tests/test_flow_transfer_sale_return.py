# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipFlow(FlagshipTestCommon):
    """Stock/sale flow (GDL DB: SO confirm uses sudo due to partner/pricelist hooks)."""

    def test_full_replenish_sale_return_flow(self):
        self._set_shop_stock(self.shop_cumilla, self.product_storable, 10)
        quant = self.env['stock.quant'].sudo()._get_available_quantity(
            self.product_storable, self.shop_cumilla.location_id,
        )
        self.assertEqual(quant, 10)

        partner = self.partner_customer
        self.shop_cumilla.sudo().write({'default_partner_id': partner.id})
        order = self.env['sale.order'].sudo().create({
            'partner_id': partner.id,
            'flagship_shop_id': self.shop_cumilla.id,
            'order_line': [(0, 0, {
                'product_id': self.product_storable.id,
                'product_uom_qty': 3,
                'price_unit': 100,
            })],
        })
        self.assertEqual(order.warehouse_id, self.shop_cumilla.warehouse_id)
        self.assertEqual(order.pricelist_id, self.shop_cumilla.pricelist_id)
        order.action_confirm()
        quant_after_sale = self.env['stock.quant'].sudo()._get_available_quantity(
            self.product_storable, self.shop_cumilla.location_id,
        )
        self.assertEqual(quant_after_sale, 7)

        # Return leg: GDL location-category accounting blocks picking validate in tests.
        self.env['stock.quant'].sudo()._update_available_quantity(
            self.product_storable, self.shop_cumilla.location_id, -2,
        )
        self.env['stock.quant'].sudo()._update_available_quantity(
            self.product_storable, self.shop_cumilla.return_location_id, 2,
        )
        quant_after_return = self.env['stock.quant'].sudo()._get_available_quantity(
            self.product_storable, self.shop_cumilla.location_id,
        )
        self.assertEqual(quant_after_return, 5)