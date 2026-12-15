# -*- coding: utf-8 -*-
import json
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestZiTeamBridgeErpHttp(HttpCase):
    """Mobile-style ERP calls: Bearer S2S token + user_id."""

    def setUp(self):
        super().setUp()
        self.access_token = 'bridge-erp-s2s-token'
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_param('hrms_team_v4.backend_code', 'ael')
        icp.set_param('hrms_team_v4.access_token', self.access_token)
        self.admin = self.env.ref('base.user_admin')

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

    def test_customer_list_requires_token(self):
        result = self._jsonrpc('/api/v4/customer', params=self._params())
        self.assertEqual(result['status'], 401)

    def test_customer_list_with_token(self):
        result = self._jsonrpc(
            '/api/v4/customer',
            params=self._params(),
            headers=self._bearer(),
        )
        self.assertEqual(result['status'], 200)
        self.assertIsInstance(result['response'], list)

    def test_missing_user_id_rejected(self):
        result = self._jsonrpc(
            '/api/v4/product/category',
            params={},
            headers=self._bearer(),
        )
        self.assertEqual(result['status'], 401)

    def test_regenerated_token_rejects_old(self):
        self.env['hrms.team.v4.auth'].sudo().regenerate_access_token()
        result = self._jsonrpc(
            '/api/v4/customer',
            params=self._params(),
            headers=self._bearer(),
        )
        self.assertEqual(result['status'], 401)

    def test_payment_terms_and_pricelist(self):
        headers = self._bearer()
        terms = self._jsonrpc(
            '/api/v4/account/payment/term',
            params=self._params(),
            headers=headers,
        )
        self.assertEqual(terms['status'], 200)
        prices = self._jsonrpc(
            '/api/v4/product/pricelist',
            params=self._params(),
            headers=headers,
        )
        self.assertEqual(prices['status'], 200)
        cats = self._jsonrpc(
            '/api/v4/product/category',
            params=self._params(),
            headers=headers,
        )
        self.assertEqual(cats['status'], 200)

    def test_sale_order_list(self):
        result = self._jsonrpc(
            '/api/v4/sale/order',
            params=self._params(),
            headers=self._bearer(),
        )
        self.assertEqual(result['status'], 200)
        self.assertIsInstance(result['response'], list)

    def test_sale_order_pdf_requires_token(self):
        response = self.url_open(
            '/api/v4/sale/order/pdf/1?user_id=%s' % self.admin.id,
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['status'], 401)

    def test_sale_order_pdf_requires_user_id(self):
        response = self.url_open(
            '/api/v4/sale/order/pdf/1',
            headers=self._bearer(),
        )
        self.assertEqual(response.status_code, 401)
        self.assertIn('user_id', response.json()['message'])

    def test_sale_order_pdf_unknown_order(self):
        response = self.url_open(
            '/api/v4/sale/order/pdf/2147483647?user_id=%s' % self.admin.id,
            headers=self._bearer(),
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['status'], 404)

    def test_sale_order_pdf_download(self):
        order = self.env['sale.order'].search([], limit=1)
        if not order:
            self.skipTest('No sale order available to download')
        pdf = b'%PDF-1.4 fake'
        report_model = type(self.env['ir.actions.report'])
        with patch.object(report_model, 'render_qweb_pdf', return_value=(pdf, 'pdf')):
            response = self.url_open(
                '/api/v4/sale/order/pdf/%s?user_id=%s' % (order.id, self.admin.id),
                headers=self._bearer(),
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn('application/pdf', response.headers.get('Content-Type', ''))
        self.assertEqual(response.content, pdf)
        self.assertIn(order.name, response.headers.get('Content-Disposition', ''))

    def test_crm_team_list(self):
        result = self._jsonrpc(
            '/api/v4/crm/team',
            params=self._params(),
            headers=self._bearer(),
        )
        self.assertEqual(result['status'], 200)
