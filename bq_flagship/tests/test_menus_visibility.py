# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipMenus(FlagshipTestCommon):

    def test_flagship_user_menu_contains_flagship_root(self):
        Menu = self.env['ir.ui.menu'].with_user(self.user_cumilla)
        visible = Menu._visible_menu_ids()
        root = self.env.ref('bq_flagship.menu_flagship_root')
        self.assertIn(root.id, visible)
        inv_menu = self.env.ref('stock.menu_stock_root', raise_if_not_found=False)
        if inv_menu:
            self.assertNotIn(inv_menu.id, visible)