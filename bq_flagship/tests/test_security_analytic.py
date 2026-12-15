# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import FlagshipTestCommon


@tagged('post_install', '-at_install', 'bq_flagship')
class TestFlagshipSecurityAnalytic(FlagshipTestCommon):

    def test_flagship_user_no_analytic_line_or_tag_access(self):
        user = self.user_cumilla
        for model in (
            'account.analytic.line',
            'account.analytic.tag',
        ):
            self.assertFalse(
                self.env[model].with_user(user).check_access_rights(
                    'read', raise_exception=False,
                ),
                msg=model,
            )

    def test_flagship_user_shop_analytic_account_only(self):
        user = self.user_cumilla
        env = self.env['account.analytic.account'].with_user(user)
        shop_account = self.shop_cumilla.analytic_account_id
        self.assertTrue(shop_account)
        env.browse(shop_account.id).read(['name'])

        other = self.env['account.analytic.account'].sudo().create({
            'name': 'HQ-only analytic',
            'company_id': self.company.id,
            'group_id': self.analytic_group.id,
        })
        with self.assertRaises(AccessError):
            env.browse(other.id).read(['name'])

    def test_flagship_user_read_sale_order_with_analytic(self):
        self._ensure_flagship_catalog(self.partner_customer, self.product_storable)
        order = self.env['sale.order'].with_user(self.user_cumilla).create({
            'partner_id': self.partner_customer.id,
            'flagship_shop_id': self.shop_cumilla.id,
        })
        self.assertEqual(
            order.analytic_account_id,
            self.shop_cumilla.analytic_account_id,
        )
        data = order.read(['name', 'analytic_account_id'])
        self.assertEqual(data[0]['id'], order.id)
        self.assertEqual(
            data[0]['analytic_account_id'][0],
            self.shop_cumilla.analytic_account_id.id,
        )

    def test_flagship_user_shop_analytic_group_only(self):
        user = self.user_cumilla
        env = self.env['account.analytic.group'].with_user(user)
        shop_group = self.shop_cumilla.analytic_group_id or self.shop_cumilla.analytic_account_id.group_id
        self.assertTrue(shop_group)
        env.browse(shop_group.id).read(['name'])

        other = self.env['account.analytic.group'].sudo().create({
            'name': 'Other group',
            'company_id': self.company.id,
        })
        with self.assertRaises(AccessError):
            env.browse(other.id).read(['name'])