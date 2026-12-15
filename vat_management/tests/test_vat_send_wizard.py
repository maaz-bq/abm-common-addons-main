# -*- coding: utf-8 -*-
import json
import uuid
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.vat_management.wizard import vat_data_send_wizard as wizard_module

_orig_get_source = wizard_module.VatDataSendWizard._get_source_model_and_domain


class _FakeResponse(object):
    def __init__(self, status_code, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text if text is not None else json.dumps(self._payload)

    def json(self):
        return self._payload


@tagged('post_install', '-at_install', 'vat_management')
class TestVatSendWizard(TransactionCase):

    _uom_numeric_seq = 920_000_000

    def _next_numeric_uom_identifier(self):
        TestVatSendWizard._uom_numeric_seq += 1
        return str(TestVatSendWizard._uom_numeric_seq)

    def setUp(self):
        super().setUp()
        self.env = self.env(context=dict(
            self.env.context,
            test_queue_job_no_delay=True,
        ))
        self.env['vat.api.config'].search([('active', '=', True)]).write({'active': False})
        self.config = self.env['vat.api.config'].create({
            'name': 'Test VAT API',
            'base_url': 'https://abm-vat-tax.vercel.app',
            'active': True,
            'batch_limit': 500,
            'sync_phase2_enabled': False,
        })
        self.uom = self.env['uom.uom'].create({
            'name': 'VAT Test UoM %s' % self.env.cr.dbname,
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor_inv': 1.0,
            'factor': 2.0,
            'rounding': 0.01,
            'unique_identifier': self._next_numeric_uom_identifier(),
        })

    def _patch_single_unit_source(self, uom):
        uom_id = uom.id
        wizard_model = type(self.env['vat.data.send.wizard'])

        def _narrow(wizard_self):
            model, domain = _orig_get_source(wizard_self)
            if model == 'uom.uom':
                return model, domain + [('id', '=', uom_id)]
            return model, domain

        return patch.object(wizard_model, '_get_source_model_and_domain', _narrow)

    def _latest_bulk_run(self):
        return self.env['vat.data.send.run'].search([], order='id desc', limit=1)

    def test_one_click_creates_multiple_bulk_runs_by_batch_limit(self):
        self.config.write({'batch_limit': 1})
        uom_b = self.env['uom.uom'].create({
            'name': 'VAT Chunk B %s' % self.env.cr.dbname,
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'bigger',
            'factor_inv': 1.0,
            'factor': 2.0,
            'rounding': 0.01,
            'unique_identifier': self._next_numeric_uom_identifier(),
        })
        uom_ids = sorted([self.uom.id, uom_b.id])
        wizard_model = type(self.env['vat.data.send.wizard'])

        def _two_units(wizard_self):
            model, domain = _orig_get_source(wizard_self)
            if model == 'uom.uom':
                return model, domain + [('id', 'in', uom_ids)]
            return model, domain

        before = self.env['vat.data.send.run'].search_count([])
        with patch.object(wizard_model, '_get_source_model_and_domain', _two_units), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ):
            wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})
            wizard.action_send_data()
        runs = self.env['vat.data.send.run'].search(
            [], order='id desc', limit=2,
        )
        self.assertEqual(len(runs), 2)
        self.assertEqual(runs.mapped('chunk_total'), [2, 2])
        self.assertEqual(sorted(runs.mapped('chunk_index')), [1, 2])
        self.assertIn('2 jobs', wizard.result_message or '')
        self.assertEqual(
            self.env['vat.data.send.run'].search_count([]),
            before + 2,
        )

    def test_missing_totp_secret_blocks_send(self):
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})
        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='',
        ):
            with self.assertRaises(UserError) as err:
                wizard.action_send_data()
        self.assertIn('TOTP_SECRET', str(err.exception))

    def test_send_unit_success_marks_sent_code_and_log(self):
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})
        unit_code = self.uom.unique_identifier
        post_calls = []

        def fake_post(url, data, headers, timeout, verify):
            post_calls.append((url, data, headers))
            self.assertIn('/api/units', url)
            self.assertEqual(headers.get('X-TOTP-Code'), '123456')
            self.assertIn('Idempotency-Key', headers)
            body = json.loads(data)
            self.assertEqual(body[0]['UNITCODE'], unit_code)
            return _FakeResponse(201, {'ok': True, 'table': 'UNITINFO', 'created': 1})

        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.generate_totp',
            return_value='123456',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.requests.post',
            side_effect=fake_post,
        ):
            wizard.action_send_data()

        run = self._latest_bulk_run()
        self.assertEqual(len(post_calls), 1, run.result_message)
        self.assertIn('1 succeeded', run.result_message or '')
        self.assertIn('Bulk send queued', wizard.result_message or '')
        sent = self.env['vat.api.sent.code'].sudo().search([
            ('target_model', '=', 'unit'),
            ('code', '=', unit_code),
        ])
        self.assertTrue(sent, wizard.result_message)
        log = self.env['vat.api.log'].search([
            ('target_model', '=', 'unit'),
            ('http_status', '=', 201),
            ('request_preview', 'ilike', unit_code),
        ], order='id desc', limit=1)
        self.assertTrue(log.success)

    def test_401_then_201_retry(self):
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})
        calls = {'n': 0}

        def fake_post(*args, **kwargs):
            calls['n'] += 1
            if calls['n'] == 1:
                return _FakeResponse(401, {'ok': False, 'error': 'Unauthorized'})
            return _FakeResponse(201, {'ok': True, 'created': 1})

        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.generate_totp',
            return_value='654321',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.requests.post',
            side_effect=fake_post,
        ):
            wizard.action_send_data()

        self.assertEqual(calls['n'], 2)

    def test_409_does_not_mark_codes_sent(self):
        code = self._next_numeric_uom_identifier()
        self.uom.write({'unique_identifier': code})
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})

        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.generate_totp',
            return_value='111111',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.requests.post',
            return_value=_FakeResponse(
                409,
                {'ok': False, 'message': 'Unit code already exists: %s' % code},
            ),
        ):
            wizard.action_send_data()

        sent = self.env['vat.api.sent.code'].search([
            ('target_model', '=', 'unit'),
            ('code', '=', code),
        ])
        self.assertFalse(sent)

    def test_200_counts_as_success(self):
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})

        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.generate_totp',
            return_value='123456',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.requests.post',
            return_value=_FakeResponse(200, {'ok': True, 'code': 'UPDATED', 'updated': 1}),
        ):
            wizard.action_send_data()

        run = self._latest_bulk_run()
        self.assertIn('1 succeeded', run.result_message or '')

    def test_already_sent_code_is_posted_again(self):
        unit_code = self.uom.unique_identifier
        self.env['vat.api.sent.code'].sudo().mark_codes('unit', [unit_code])
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})
        calls = {'n': 0}

        def fake_post(*args, **kwargs):
            calls['n'] += 1
            return _FakeResponse(200, {'ok': True, 'code': 'UPDATED', 'updated': 1})

        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.generate_totp',
            return_value='123456',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.requests.post',
            side_effect=fake_post,
        ):
            wizard.action_send_data()

        self.assertEqual(calls['n'], 1, self._latest_bulk_run().result_message)

    def test_429_waits_once_then_retries(self):
        wizard = self.env['vat.data.send.wizard'].create({'target_model': 'unit'})
        calls = {'n': 0}
        slept = []

        def fake_post(*args, **kwargs):
            calls['n'] += 1
            if calls['n'] == 1:
                return _FakeResponse(429, {'ok': False, 'code': 'RATE_LIMIT', 'retryAfter': 1})
            return _FakeResponse(201, {'ok': True, 'code': 'CREATED', 'created': 1})

        with self._patch_single_unit_source(self.uom), patch(
            'odoo.addons.vat_management.wizard.vat_data_send_wizard.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.totp_secret_from_env',
            return_value='C5GX6M3QGQWRWLK7',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.generate_totp',
            return_value='123456',
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.time.sleep',
            side_effect=lambda seconds: slept.append(seconds),
        ), patch(
            'odoo.addons.vat_management.models.vat_api_gateway.requests.post',
            side_effect=fake_post,
        ):
            wizard.action_send_data()

        self.assertEqual(calls['n'], 2)
        self.assertEqual(slept, [1])
        self.assertIn('1 succeeded', self._latest_bulk_run().result_message or '')

    def test_branch_domain_requires_vat_sale_branch(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'branch'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'stock.location')
        self.assertIn(('vat_sale_branch', '=', True), domain)
        self.assertIn(('usage', '=', 'internal'), domain)
        self.assertIn(('state', '=', 'done'), domain)
        self.assertIn(('store_no', '!=', False), domain)
        self.assertIn(('branch_sync_ok', '=', False), domain)

    def test_customer_domain_includes_non_vendor_types(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'customer'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'res.partner')
        self.assertIn(('mobile_customer_type', 'not in', ['vendor']), domain)
        self.assertIn(('customer_sync_ok', '=', False), domain)

    def test_supplier_domain_excludes_synced(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'supplier'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'res.partner')
        self.assertIn(('supplier_sync_ok', '=', False), domain)

    def test_unit_domain_excludes_synced(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'unit'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'uom.uom')
        self.assertIn(('unit_sync_ok', '=', False), domain)

    def test_product_domain_excludes_synced(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'product'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'product.product')
        self.assertIn(('product_sync_ok', '=', False), domain)
        self.assertIn(
            ('product_tmpl_id.product_tags_ids.vat_finished_goods', '=', True),
            domain,
        )

    def test_raw_material_domain_excludes_synced(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'raw_material'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'product.product')
        self.assertIn(('raw_material_sync_ok', '=', False), domain)

    def test_unit_domain_excludes_archived_uom(self):
        archived = self.env['uom.uom'].with_context(active_test=False).create({
            'name': 'VAT Archived UoM %s' % self.env.cr.dbname,
            'category_id': self.env.ref('uom.product_uom_categ_unit').id,
            'uom_type': 'reference',
            'rounding': 0.01,
            'unique_identifier': self._next_numeric_uom_identifier(),
            'active': False,
        })
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'unit'})
        model_name, domain = wizard._source_search_domain()
        self.assertEqual(model_name, 'uom.uom')
        self.assertIn(('active', '=', True), domain)
        self.assertNotIn(archived, wizard._source_record_env(model_name).search(domain))
