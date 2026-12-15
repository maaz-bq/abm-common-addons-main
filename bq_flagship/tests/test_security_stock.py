# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipSecurityStock(FlagshipTestCommon):

    def test_cross_shop_picking_hidden(self):
        picking = self._create_transfer_picking_draft(
            self.shop_cumilla, self.product_storable, 5,
        )
        pickings = picking
        self.assertTrue(pickings)
        with self.assertRaises(AccessError):
            pickings.with_user(self.user_banani).read(['name'])

    def test_user_without_shop_sees_no_flagship_pickings(self):
        found = self.env['stock.picking'].with_user(self.user_none).search([
            ('flagship_shop_id', '!=', False),
        ])
        self.assertFalse(found)

    def test_dual_shop_user_sees_both(self):
        self._create_transfer_picking_draft(self.shop_cumilla, self.product_storable, 1)
        self._create_transfer_picking_draft(self.shop_banani, self.product_storable, 1)
        found = self.env['stock.picking'].with_user(self.user_both).search([
            ('flagship_shop_id', 'in', [self.shop_cumilla.id, self.shop_banani.id]),
        ])
        self.assertEqual(len(found), 2)