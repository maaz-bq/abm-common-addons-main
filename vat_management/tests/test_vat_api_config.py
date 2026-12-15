# -*- coding: utf-8 -*-
from unittest.mock import patch

import requests
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatApiConfig(TransactionCase):

    def test_endpoint_mapping_defaults(self):
        config = self.env['vat.api.config'].create({
            'name': 'Test VAT API',
            'base_url': 'https://abm-vat-tax.vercel.app',
            'active': False,
        })
        self.assertEqual(config._get_endpoint_for('branch'), '/api/branches')
        self.assertEqual(config._get_endpoint_for('customer'), '/api/customers')
        self.assertEqual(config._get_endpoint_for('supplier'), '/api/suppliers')
        self.assertEqual(config._get_endpoint_for('product'), '/api/products')
        self.assertEqual(config._get_endpoint_for('unit'), '/api/units')
        self.assertEqual(config._get_endpoint_for('sale'), '/api/sales')
        self.assertEqual(config._get_endpoint_for('credit_note'), '/api/credit-debit-notes')
        self.assertEqual(config._get_endpoint_for('purchase'), '/api/purchases')
        self.assertEqual(config._get_endpoint_for('opening_stock'), '/api/opening-stock')
        self.assertEqual(config._get_endpoint_for('raw_material'), '/api/raw-materials')
        self.assertEqual(config._get_endpoint_for('wastage'), '/api/wastage')

    def test_api_settings_action_load_views(self):
        """Web client opens API Settings with list+form; load_views must return both."""
        action = self.env.ref('vat_management.action_vat_api_config')
        from odoo.addons.web.controllers.main import fix_view_modes

        action_dict = fix_view_modes(action.read()[0])
        views = action_dict['views']
        self.assertIn('list', [v[1] for v in views])
        result = self.env['vat.api.config'].load_views(views)
        self.assertIn('list', result['fields_views'])
        self.assertIn('form', result['fields_views'])
        self.assertIn('<tree', result['fields_views']['list']['arch'])

    def test_active_config_matches_ui_defaults(self):
        """Align with API Settings / VAT API form (base URL and paths)."""
        # Hermetic: the live DB config may point at a local gateway, so check model defaults.
        self.env['vat.api.config'].search([('active', '=', True)]).write({'active': False})
        config = self.env['vat.api.config'].create({'name': 'Defaults check'})
        self.assertTrue(config.active)
        self.assertEqual(config.base_url.rstrip('/'), 'https://abm-vat-tax.vercel.app')
        self.assertEqual(config.timeout, 30)
        self.assertEqual(config.batch_size, 100)
        self.assertEqual(config.batch_limit, 3000)
        self.assertTrue(config.verify_ssl)
        self.assertEqual(config.http_max_body_bytes, 800000)
        self.assertTrue(config.auto_sync_batch_http)

    def test_batch_limits_must_be_positive(self):
        config = self.env['vat.api.config'].create({
            'name': 'Batch limits',
            'active': False,
        })
        with self.assertRaises(UserError):
            config.write({'batch_size': 0})

    def test_effective_http_batch_size(self):
        config = self.env['vat.api.config'].create({
            'name': 'Effective batch',
            'active': False,
            'batch_size': 250,
        })
        self.assertEqual(config.effective_http_batch_size(), 250)
        config.write({'batch_size': 5000})
        self.assertEqual(config.effective_http_batch_size(), 1000)
        self.assertEqual(config.auto_sync_sweep_limit(), 3000)

    def test_test_connection_reports_unreachable(self):
        config = self.env['vat.api.config'].create({
            'name': 'Local gateway',
            'base_url': 'http://10.14.0.192:3010',
            'active': False,
        })
        with patch(
            'odoo.addons.vat_management.models.vat_api_config.requests.get',
            side_effect=requests.exceptions.ConnectionError('refused'),
        ):
            with self.assertRaises(UserError) as err:
                config.action_test_connection()
        self.assertIn('Odoo server', str(err.exception))

    def test_test_connection_success_without_totp(self):
        config = self.env['vat.api.config'].create({
            'name': 'Local gateway',
            'base_url': 'http://10.14.0.192:3010',
            'active': False,
        })
        fake_response = type('R', (), {'status_code': 401, 'text': ''})()

        with patch(
            'odoo.addons.vat_management.models.vat_api_config.totp_secret_from_env',
            return_value='',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_config.requests.get',
            return_value=fake_response,
        ):
            action = config.action_test_connection()
        self.assertEqual(action['tag'], 'display_notification')
        self.assertEqual(action['params']['type'], 'warning')
        self.assertIn('401', action['params']['message'])

    def test_test_connection_success_with_totp(self):
        config = self.env['vat.api.config'].create({
            'name': 'Conn test',
            'base_url': 'http://10.14.0.192:3010',
            'active': False,
        })

        class _Resp(object):
            status_code = 200
            text = '{"ok":true,"marked":false,"rows":[]}'

            def json(self):
                return {'ok': True, 'marked': False, 'rows': []}

        with patch(
            'odoo.addons.vat_management.models.vat_api_config.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_config.generate_totp',
            return_value='123456',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_config.requests.get',
            return_value=_Resp(),
        ) as mock_get:
            action = config.action_test_connection()
        self.assertEqual(action['params']['type'], 'success')
        self.assertIn('HTTP 200', action['params']['message'])
        call_kw = mock_get.call_args[1]
        self.assertEqual(call_kw['headers'].get('X-TOTP-Code'), '123456')
        self.assertEqual(call_kw['params'].get('UNITCODE'), '__odoo_connection_test__')

    def test_test_connection_network_error(self):
        config = self.env['vat.api.config'].create({
            'name': 'Conn fail',
            'base_url': 'http://10.14.0.192:3010',
            'active': False,
        })
        with patch(
            'odoo.addons.vat_management.models.vat_api_config.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_config.generate_totp',
            return_value='123456',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_config.requests.get',
            side_effect=requests.exceptions.ConnectionError('No route to host'),
        ):
            with self.assertRaises(UserError) as err:
                config.action_test_connection()
        self.assertIn('Could not connect', str(err.exception))
