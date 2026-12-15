# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipSecurityPricelist(FlagshipTestCommon):

    def test_manager_edits_own_items(self):
        manager = self.env['res.users'].sudo().create({
            'name': 'Cumilla Manager',
            'login': 'cumilla_mgr@test.com',
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.company.ids)],
            'groups_id': [(6, 0, [self.group_manager.id])],
        })
        self.shop_cumilla.sudo().write({'user_ids': [(4, manager.id)]})
        item = self.env['product.pricelist.item'].with_user(manager).create({
            'pricelist_id': self.shop_cumilla.pricelist_id.id,
            'applied_on': '3_global',
            'compute_price': 'fixed',
            'fixed_price': 50,
        })
        self.assertTrue(item)

    def test_user_cannot_write_other_shop_pricelist(self):
        with self.assertRaises(AccessError):
            self.shop_banani.pricelist_id.with_user(self.user_cumilla).write({'name': 'Hacked'})