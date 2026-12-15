# -*- coding: utf-8 -*-
import json

from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.zi_team_bridge.utils.product_domain import (
    product_active_domain,
    product_catalog_domain,
)


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestProductDomain(TransactionCase):
    """Domain rules for product_list vs product/stock (AEL app_sell gap)."""

    def test_active_domain_defaults_to_active_only(self):
        domain = product_active_domain(self.env, {})
        self.assertEqual(domain, [('active', '=', True)])

    def test_catalog_domain_without_app_sell_field(self):
        Product = self.env['product.product']
        if 'app_sell' in Product._fields:
            self.skipTest('app_sell installed; covered by flagged/unflagged tests')
        domain = product_catalog_domain(self.env, {})
        self.assertEqual(domain, [('active', '=', True)])

    def test_catalog_returns_active_when_app_sell_unused(self):
        """AEL-style: app_sell field exists but no product flagged → same as stock."""
        Product = self.env['product.product']
        if 'app_sell' not in Product._fields:
            self.skipTest('app_sell field not on product')
        tmpl = self.env['product.template'].create({
            'name': 'AEL Test Product',
            'app_sell': False,
            'list_price': 10.0,
        })
        product = tmpl.product_variant_id
        domain = product_catalog_domain(self.env, {})
        self.assertIn(product, Product.search(domain))

    def test_catalog_filters_app_sell_when_flagged_products_exist(self):
        Product = self.env['product.product']
        if 'app_sell' not in Product._fields:
            self.skipTest('app_sell field not on product')
        sold = self.env['product.template'].create({
            'name': 'Catalog Sold',
            'app_sell': True,
        })
        hidden = self.env['product.template'].create({
            'name': 'Catalog Hidden',
            'app_sell': False,
        })
        domain = product_catalog_domain(self.env, {})
        found = Product.search(domain)
        self.assertIn(sold.product_variant_id, found)
        self.assertNotIn(hidden.product_variant_id, found)

    def test_catalog_app_sell_only_param(self):
        Product = self.env['product.product']
        if 'app_sell' not in Product._fields:
            self.skipTest('app_sell field not on product')
        sold = self.env['product.template'].create({
            'name': 'Only Sold',
            'app_sell': True,
        })
        self.env['product.template'].create({
            'name': 'Only Hidden',
            'app_sell': False,
        })
        domain = product_catalog_domain(self.env, {'app_sell_only': True})
        found = Product.search(domain)
        self.assertIn(sold.product_variant_id, found)
        self.assertEqual(len(found), 1)


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestV4ProductHttp(HttpCase):
    """HTTP: product_list and product/stock return the same active products."""

    def setUp(self):
        super().setUp()
        self.access_token = 'bridge-product-test-token'
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_param('hrms_team_v4.backend_code', 'ael')
        icp.set_param('hrms_team_v4.access_token', self.access_token)
        self.admin = self.env.ref('base.user_admin')
        self.product_tmpl = self.env['product.template'].create({
            'name': 'HTTP Test Product',
            'list_price': 99.0,
            'type': 'product',
        })
        if 'app_sell' in self.env['product.template']._fields:
            self.product_tmpl.write({'app_sell': False})

    def _jsonrpc(self, route, params=None, headers=None):
        headers = headers or {}
        headers.setdefault('Content-Type', 'application/json')
        data = json.dumps({
            'jsonrpc': '2.0',
            'method': 'call',
            'params': params or {},
            'id': 1,
        })
        response = self.url_open(route, data=data.encode('utf-8'), headers=headers)
        body = response.json()
        if 'error' in body:
            raise AssertionError(body['error'])
        return body.get('result')

    def _bearer(self):
        return {'Authorization': 'Bearer %s' % self.access_token}

    def _params(self, **extra):
        params = {'user_id': self.admin.id}
        params.update(extra)
        return params

    def test_product_list_and_stock_both_return_active_product(self):
        headers = self._bearer()
        product_id = self.product_tmpl.product_variant_id.id

        listing = self._jsonrpc(
            '/api/v4/product_list',
            params=self._params(),
            headers=headers,
        )
        self.assertEqual(listing['status'], 200)
        list_ids = {row['id'] for row in listing['response']}
        self.assertIn(product_id, list_ids)

        stock = self._jsonrpc(
            '/api/v4/product/stock',
            params=self._params(),
            headers=headers,
        )
        self.assertEqual(stock['status'], 200)
        stock_ids = {row['id'] for row in stock['response']}
        self.assertIn(product_id, stock_ids)
